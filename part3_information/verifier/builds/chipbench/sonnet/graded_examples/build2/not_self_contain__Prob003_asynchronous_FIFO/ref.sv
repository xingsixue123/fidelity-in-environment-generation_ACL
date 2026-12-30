// Reference model for the asynchronous FIFO (Gray-pointer FIFO, 2-FF synchronisers).
// Timing (pinned by the prompt):
//  * wfull rises right after the wclk edge that writes the last free entry, rempty right after the rclk edge that
//    reads the last stored entry (both are combinational functions of the registered pointers).
//  * A pointer change (bin pointer at edge E0 of its own clock) reaches the other domain
//    "one edge of its own clock plus two edges of the other clock later":
//      E0 : bin pointer updates
//      E1 : (next edge of the same clock) registered Gray pointer
//      F1 : first edge of the other clock after E1 : 1st synchroniser flop
//      F2 : second edge of the other clock         : 2nd synchroniser flop -> flag updates right after F2
//  * wrstn / rrstn are asynchronous active-low resets of their own domain (all flops of that domain).
//  * rdata is the registered read port of the RAM (updates on an accepted read only).

// Evaluation-supplied RAM (exact copy of the prompt module; candidates must not define it)
module dual_port_RAM #(parameter DEPTH = 16,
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

// private copy used by RefModule
module Ref_dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
    input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
    input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
    always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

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

    // ---------------- write domain ----------------
    reg  [AW:0] wbin;          // binary write pointer (updates at the writing edge)
    reg  [AW:0] wptr;          // Gray write pointer, registered one wclk edge later
    reg  [AW:0] rq1, rq2;      // read Gray pointer synchronised into wclk
    wire [AW:0] wgray = wbin ^ (wbin >> 1);

    // ---------------- read domain ----------------
    reg  [AW:0] rbin;
    reg  [AW:0] rptr;
    reg  [AW:0] wq1, wq2;      // write Gray pointer synchronised into rclk
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    assign wfull  = (wgray == {~rq2[AW:AW-1], rq2[AW-2:0]});
    assign rempty = (rgray == wq2);

    wire wenc = winc & ~wfull;
    wire renc = rinc & ~rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0;
            wptr <= 0;
            rq1  <= 0;
            rq2  <= 0;
        end else begin
            if (wenc) wbin <= wbin + 1'b1;
            wptr <= wgray;
            rq1  <= rptr;
            rq2  <= rq1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0;
            rptr <= 0;
            wq1  <= 0;
            wq2  <= 0;
        end else begin
            if (renc) rbin <= rbin + 1'b1;
            rptr <= rgray;
            wq1  <= wptr;
            wq2  <= wq1;
        end
    end

    Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(wenc), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(renc), .raddr(rbin[AW-1:0]), .rdata(rdata)
    );
endmodule
