// Reference: asynchronous FIFO (gray-coded n+1-bit pointers, two-flop synchronizers).
//  * wfull / rempty are combinational compares of registered pointers, so they change right after the clock edge
//    that updates the own pointer, or the second edge of the own clock after the other pointer changed
//    (other-domain edge 0: pointer register changes; edge 1: sync stage 1; edge 2: sync stage 2).
//  * wrstn / rrstn are asynchronous active-low resets of their own domain only.
module Ref_dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);
reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
always @(posedge wclk) begin
    if(wenc)
        RAM_MEM[waddr] <= wdata;
end
always @(posedge rclk) begin
    if(renc)
        rdata <= RAM_MEM[raddr];
end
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

    reg  [AW:0] wbin, rbin;
    wire [AW:0] wgray = (wbin >> 1) ^ wbin;
    wire [AW:0] rgray = (rbin >> 1) ^ rbin;
    reg  [AW:0] wgray_s1, wgray_s2;   // write pointer synchronised into the read domain
    reg  [AW:0] rgray_s1, rgray_s2;   // read pointer synchronised into the write domain

    assign wfull  = (wgray == {~rgray_s2[AW:AW-1], rgray_s2[AW-2:0]});
    assign rempty = (rgray == wgray_s2);

    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) wbin <= 0;
        else if (wen) wbin <= wbin + 1'b1;
    end
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) rbin <= 0;
        else if (ren) rbin <= rbin + 1'b1;
    end
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin wgray_s1 <= 0; wgray_s2 <= 0; end
        else begin wgray_s1 <= wgray; wgray_s2 <= wgray_s1; end
    end
    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin rgray_s1 <= 0; rgray_s2 <= 0; end
        else begin rgray_s1 <= rgray; rgray_s2 <= rgray_s1; end
    end

    Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(wen), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(ren), .raddr(rbin[AW-1:0]), .rdata(rdata));
endmodule
