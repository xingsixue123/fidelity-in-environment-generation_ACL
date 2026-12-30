`timescale 1 ps/1 ps
// Reference: asynchronous FIFO (Gray-coded pointers, 2-flop synchronizers).
//  write domain: wbin advances at a wclk edge when winc=1 && wfull=0
//                wgray <= gray(wbin) at every wclk edge (one wclk edge after the change)
//                wq1/wq2: rgray synchronized by two wclk edges
//                wfull = (gray(wbin) == {~wq2[MSB:MSB-1], wq2[MSB-2:0]})  (current pointer)
//  read domain : rbin advances at an rclk edge when rinc=1 && rempty=0
//                rgray <= gray(rbin) at every rclk edge
//                rq1/rq2: wgray synchronized by two rclk edges
//                rempty = (gray(rbin) == rq2)
//  => wfull rises right after the edge writing the last free entry, rempty right after the
//     edge reading the last entry; a pointer change is seen by the other domain one edge of
//     its own clock plus two edges of the other clock later.
//  rdata: registered RAM output, updated at the rclk edge performing a read.
module Ref_afifo_dpram #(parameter DEPTH = 16, parameter WIDTH = 8) (
    input  wire                     wclk,
    input  wire                     wenc,
    input  wire [$clog2(DEPTH)-1:0] waddr,
    input  wire [WIDTH-1:0]         wdata,
    input  wire                     rclk,
    input  wire                     renc,
    input  wire [$clog2(DEPTH)-1:0] raddr,
    output reg  [WIDTH-1:0]         rdata
);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    always @(posedge wclk) if (wenc) mem[waddr] <= wdata;
    always @(posedge rclk) if (renc) rdata <= mem[raddr];
endmodule

module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16) (
    input  wire             wclk,
    input  wire             rclk,
    input  wire             wrstn,
    input  wire             rrstn,
    input  wire             winc,
    input  wire             rinc,
    input  wire [WIDTH-1:0] wdata,
    output wire             wfull,
    output wire             rempty,
    output wire [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    reg  [AW:0] wbin, wgray, wq1, wq2;
    reg  [AW:0] rbin, rgray, rq1, rq2;
    wire [AW:0] wgray_now = wbin ^ (wbin >> 1);
    wire [AW:0] rgray_now = rbin ^ (rbin >> 1);
    wire        wen = winc && !wfull;
    wire        ren = rinc && !rempty;

    // write clock domain
    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= '0; wgray <= '0; wq1 <= '0; wq2 <= '0;
        end else begin
            if (wen) wbin <= wbin + 1'b1;
            wgray <= wgray_now;
            wq1   <= rgray;
            wq2   <= wq1;
        end
    end

    // read clock domain
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= '0; rgray <= '0; rq1 <= '0; rq2 <= '0;
        end else begin
            if (ren) rbin <= rbin + 1'b1;
            rgray <= rgray_now;
            rq1   <= wgray;
            rq2   <= rq1;
        end
    end

    assign wfull  = (wgray_now == {~wq2[AW:AW-1], wq2[AW-2:0]});
    assign rempty = (rgray_now == rq2);

    Ref_afifo_dpram #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(wen), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(ren), .raddr(rbin[AW-1:0]), .rdata(rdata));
endmodule
