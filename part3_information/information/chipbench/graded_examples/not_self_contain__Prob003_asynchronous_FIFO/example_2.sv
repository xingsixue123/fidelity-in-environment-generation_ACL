// dual_port_RAM is provided separately and is intentionally not defined here.
module TopModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
)(
    input                  wclk,
    input                  rclk,
    input                  wrstn,
    input                  rrstn,
    input                  winc,
    input                  rinc,
    input  [WIDTH-1:0]    wdata,
    output reg             wfull,
    output reg             rempty,
    output [WIDTH-1:0]    rdata
);
    localparam ADDR = $clog2(DEPTH);
    localparam PTR  = ADDR + 1;

    reg  [PTR-1:0] wbin, wgray, rbin, rgray;
    reg  [PTR-1:0] wq1, wq2;   // write pointer synchronized into read domain (gray)
    reg  [PTR-1:0] rq1, rq2;   // read pointer synchronized into write domain (gray)

    wire [ADDR-1:0] waddr = wbin[ADDR-1:0];
    wire [ADDR-1:0] raddr = rbin[ADDR-1:0];
    wire            wenc  = winc & ~wfull;
    wire            renc  = rinc & ~rempty;

    wire [PTR-1:0] wbin_nxt  = wbin + {{(PTR-1){1'b0}}, wenc};
    wire [PTR-1:0] wgray_nxt = (wbin_nxt >> 1) ^ wbin_nxt;
    wire [PTR-1:0] rbin_nxt  = rbin + {{(PTR-1){1'b0}}, renc};
    wire [PTR-1:0] rgray_nxt = (rbin_nxt >> 1) ^ rbin_nxt;

    // full: next gray write pointer equals read pointer with its two MSBs inverted
    wire wfull_nxt  = (wgray_nxt == {~wq2[PTR-1:PTR-2], wq2[PTR-3:0]});
    // empty: next gray read pointer equals synchronized write pointer
    wire rempty_nxt = (rgray_nxt == rq2);

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(wenc), .waddr(waddr), .wdata(wdata),
        .rclk(rclk), .renc(renc), .raddr(raddr), .rdata(rdata)
    );

    // write domain
    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin  <= 0;
            wgray <= 0;
            wfull <= 1'b0;
        end else begin
            wbin  <= wbin_nxt;
            wgray <= wgray_nxt;
            wfull <= wfull_nxt;
        end
    end

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wq1 <= 0;
            wq2 <= 0;
        end else begin
            wq1 <= rgray;
            wq2 <= wq1;
        end
    end

    // read domain
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin   <= 0;
            rgray  <= 0;
            rempty <= 1'b1;
        end else begin
            rbin   <= rbin_nxt;
            rgray  <= rgray_nxt;
            rempty <= rempty_nxt;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rq1 <= 0;
            rq2 <= 0;
        end else begin
            rq1 <= wgray;
            rq2 <= rq1;
        end
    end
endmodule
