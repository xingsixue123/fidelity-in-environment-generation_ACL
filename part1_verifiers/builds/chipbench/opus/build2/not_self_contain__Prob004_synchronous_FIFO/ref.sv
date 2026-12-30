`timescale 1 ps/1 ps
// Reference: synchronous FIFO built on a registered-read dual-port RAM.
//  * write accepted at a rising edge when winc=1 and wfull=0, read when rinc=1 and rempty=0
//  * wfull / rempty reflect the occupancy right after each edge (pointer comparison,
//    no extra lag): wfull = (count == DEPTH), rempty = (count == 0)
//  * rdata is the RAM output register: updated at the edge that performs a read
//  * reset (active low) clears the pointers -> empty
module Ref_sfifo_dpram #(parameter DEPTH = 16, parameter WIDTH = 8) (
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
    input  wire             clk,
    input  wire             rst_n,
    input  wire             winc,
    input  wire             rinc,
    input  wire [WIDTH-1:0] wdata,
    output wire             wfull,
    output wire             rempty,
    output wire [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);
    reg  [AW:0] wptr, rptr;
    wire wen = winc && !wfull;
    wire ren = rinc && !rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) wptr <= '0;
        else if (wen) wptr <= wptr + 1'b1;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) rptr <= '0;
        else if (ren) rptr <= rptr + 1'b1;
    end

    assign wfull  = (wptr[AW] != rptr[AW]) && (wptr[AW-1:0] == rptr[AW-1:0]);
    assign rempty = (wptr == rptr);

    Ref_sfifo_dpram #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(clk), .wenc(wen), .waddr(wptr[AW-1:0]), .wdata(wdata),
        .rclk(clk), .renc(ren), .raddr(rptr[AW-1:0]), .rdata(rdata));
endmodule
