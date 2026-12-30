// Reference model: asynchronous FIFO (WIDTH=8, DEPTH=16 defaults).
//  - binary pointers advance on accepted writes/reads (winc&~wfull at wclk, rinc&~rempty at rclk);
//  - each domain registers the Gray code of its binary pointer one edge after it changes ("one edge
//    of its own clock"), and the other domain synchronizes that register through two flip-flops
//    ("two edges of the other clock");
//  - wfull/rempty are combinational: Gray(own binary pointer) compared with the synchronized pointer,
//    so wfull rises right after the edge writing the last free entry and rempty right after the edge
//    reading the last entry;
//  - rdata comes from the registered read port of the dual-port RAM;
//  - wrstn / rrstn: asynchronous active-low resets of the write / read domain.
module Ref_async_fifo_ram #(parameter DEPTH = 16, parameter WIDTH = 8) (
    input                          wclk,
    input                          wenc,
    input      [$clog2(DEPTH)-1:0] waddr,
    input      [WIDTH-1:0]         wdata,
    input                          rclk,
    input                          renc,
    input      [$clog2(DEPTH)-1:0] raddr,
    output reg [WIDTH-1:0]         rdata
);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    always @(posedge wclk) if (wenc) mem[waddr] <= wdata;
    always @(posedge rclk) if (renc) rdata <= mem[raddr];
endmodule

module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16) (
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
    reg  [AW:0] wbin, rbin;          // binary pointers
    reg  [AW:0] wgray_r, rgray_r;    // registered Gray pointers (own domain)
    reg  [AW:0] rq1, rq2;            // read pointer synchronized into wclk domain
    reg  [AW:0] wq1, wq2;            // write pointer synchronized into rclk domain
    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    assign wfull  = (wgray == {~rq2[AW:AW-1], rq2[AW-2:0]});
    assign rempty = (rgray == wq2);

    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wgray_r <= 0; rq1 <= 0; rq2 <= 0;
        end else begin
            if (wen) wbin <= wbin + 1'b1;
            wgray_r <= wgray;
            rq1 <= rgray_r;
            rq2 <= rq1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rgray_r <= 0; wq1 <= 0; wq2 <= 0;
        end else begin
            if (ren) rbin <= rbin + 1'b1;
            rgray_r <= rgray;
            wq1 <= wgray_r;
            wq2 <= wq1;
        end
    end

    Ref_async_fifo_ram #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(wen), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(ren), .raddr(rbin[AW-1:0]), .rdata(rdata));
endmodule
