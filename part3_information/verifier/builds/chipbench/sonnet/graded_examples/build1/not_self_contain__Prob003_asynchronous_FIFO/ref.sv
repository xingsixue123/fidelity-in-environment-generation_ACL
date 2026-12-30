`timescale 1ns/1ps
`default_nettype wire

// private copy of the provided dual-port RAM (name prefixed so it never clashes with the environment's / candidate's names)
module Ref_dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
    input                        wclk,
    input                        wenc,
    input  [$clog2(DEPTH)-1:0]   waddr,
    input  [WIDTH-1:0]           wdata,
    input                        rclk,
    input                        renc,
    input  [$clog2(DEPTH)-1:0]   raddr,
    output reg [WIDTH-1:0]       rdata
);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
    always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

// Asynchronous FIFO, gray-coded pointers, two clock domains.
//  - write accepted at a wclk edge iff winc && !wfull, read accepted at an rclk edge iff rinc && !rempty (flags sampled before the edge)
//  - wfull / rempty are the pointer comparisons: they change right after the wclk / rclk edge that writes the last free entry / reads the last stored entry
//  - a pointer change reaches the other domain ONE edge of its own clock (registered gray pointer wptr/rptr) plus TWO edges of the
//    other clock (2-flop synchroniser) later; the flag logic of the other domain then sees it immediately after that second edge
//  - rdata is the RAM output register: loaded at the rclk edge of an accepted read, held otherwise
//  - wrstn / rrstn: asynchronous active-low resets of the write / read domain (empty FIFO: wfull=0, rempty=1)
//  - rdata is X (don't care) between a reset and the first accepted read (provided RAM is not reset)
module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
)(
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

    // ---- binary and gray pointers (AW+1 bits, MSB = wrap bit) ----
    reg  [AW:0] wbin, rbin;
    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);
    reg  [AW:0] wptr, rptr;                    // registered gray pointers (the "one edge of its own clock")
    reg  [AW:0] rptr_q1, rptr_q2;              // rptr synchronised into the wclk domain
    reg  [AW:0] wptr_q1, wptr_q2;              // wptr synchronised into the rclk domain

    assign wfull  = (wgray == {~rptr_q2[AW:AW-1], rptr_q2[AW-2:0]});
    assign rempty = (rgray == wptr_q2);

    wire wenc = winc & ~wfull;
    wire renc = rinc & ~rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wptr <= 0; rptr_q1 <= 0; rptr_q2 <= 0;
        end else begin
            if (wenc) wbin <= wbin + 1'b1;
            wptr    <= wgray;
            rptr_q1 <= rptr;
            rptr_q2 <= rptr_q1;
        end
    end

    reg rd_valid;
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rptr <= 0; wptr_q1 <= 0; wptr_q2 <= 0; rd_valid <= 1'b0;
        end else begin
            if (renc) begin rbin <= rbin + 1'b1; rd_valid <= 1'b1; end
            rptr    <= rgray;
            wptr_q1 <= wptr;
            wptr_q2 <= wptr_q1;
        end
    end

    wire [WIDTH-1:0] ram_rdata;
    Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(wenc), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(renc), .raddr(rbin[AW-1:0]), .rdata(ram_rdata)
    );
    assign rdata = rd_valid ? ram_rdata : {WIDTH{1'bx}};
endmodule
