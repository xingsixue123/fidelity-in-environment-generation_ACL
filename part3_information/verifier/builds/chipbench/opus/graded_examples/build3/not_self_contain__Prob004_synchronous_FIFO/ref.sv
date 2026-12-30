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
    input              clk,
    input              rst_n,
    input              winc,
    input              rinc,
    input  [WIDTH-1:0] wdata,
    output             wfull,
    output             rempty,
    output [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    reg  [AW:0] wptr, rptr;              // pointers with one extra wrap bit
    wire [AW:0] count = wptr - rptr;     // entries currently stored

    // flags reflect the pointers right after each clock edge
    assign wfull  = (count == DEPTH);
    assign rempty = (count == 0);

    // a write is ignored while full, a read is ignored while empty
    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    reg rd_valid;   // rdata defined only after a read since the last reset
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr <= '0; rptr <= '0; rd_valid <= 1'b0;
        end else begin
            if (wen) wptr <= wptr + 1'b1;
            if (ren) begin rptr <= rptr + 1'b1; rd_valid <= 1'b1; end
        end
    end

    wire [WIDTH-1:0] ram_rdata;
    Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(clk), .wenc(wen), .waddr(wptr[AW-1:0]), .wdata(wdata),
        .rclk(clk), .renc(ren), .raddr(rptr[AW-1:0]), .rdata(ram_rdata)
    );
    assign rdata = rd_valid ? ram_rdata : {WIDTH{1'bx}};
endmodule
