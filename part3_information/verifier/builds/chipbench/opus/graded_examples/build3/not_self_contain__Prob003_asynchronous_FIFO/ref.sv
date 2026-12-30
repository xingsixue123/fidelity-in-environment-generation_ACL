`default_nettype wire

// Private copy of the provided dual-port RAM (registered read)
module Ref_dual_port_RAM #(parameter DEPTH = 16,
                           parameter WIDTH = 8) (
    input                          wclk,
    input                          wenc,
    input      [$clog2(DEPTH)-1:0] waddr,
    input      [WIDTH-1:0]         wdata,
    input                          rclk,
    input                          renc,
    input      [$clog2(DEPTH)-1:0] raddr,
    output reg [WIDTH-1:0]         rdata
);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
    always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input              wclk,
    input              rclk,
    input              wrstn,
    input              rrstn,
    input              winc,
    input              rinc,
    input  [WIDTH-1:0] wdata,
    output             wfull,
    output             rempty,
    output [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    // binary pointers (one extra wrap bit), updated on the access edge
    reg  [AW:0] wbin, rbin;
    wire [AW:0] wbin_gray = wbin ^ (wbin >> 1);
    wire [AW:0] rbin_gray = rbin ^ (rbin >> 1);
    // Gray copies registered one edge of the own clock later; these cross domains
    reg  [AW:0] wptr, rptr;
    // two-flop synchronizers
    reg  [AW:0] wq1, wq2;   // wptr in the rclk domain
    reg  [AW:0] rq1, rq2;   // rptr in the wclk domain

    assign wfull  = (wbin_gray == {~rq2[AW:AW-1], rq2[AW-2:0]});
    assign rempty = (rbin_gray == wq2);

    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= '0; wptr <= '0; rq1 <= '0; rq2 <= '0;
        end else begin
            if (wen) wbin <= wbin + 1'b1;
            wptr <= wbin_gray;
            rq1  <= rptr;
            rq2  <= rq1;
        end
    end

    // rd_valid: rdata is only defined after a read since the last read-domain reset
    reg rd_valid;
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= '0; rptr <= '0; wq1 <= '0; wq2 <= '0; rd_valid <= 1'b0;
        end else begin
            if (ren) begin rbin <= rbin + 1'b1; rd_valid <= 1'b1; end
            rptr <= rbin_gray;
            wq1  <= wptr;
            wq2  <= wq1;
        end
    end

    wire [WIDTH-1:0] ram_rdata;
    Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(wen), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(ren), .raddr(rbin[AW-1:0]), .rdata(ram_rdata)
    );
    assign rdata = rd_valid ? ram_rdata : {WIDTH{1'bx}};
endmodule
