// Reference model: asynchronous FIFO (default WIDTH=8, DEPTH=16).
// Pointers are (AW+1)-bit binary counters (clean sampling, so Gray coding is not observable).
//
//   write domain (wclk, async reset wrstn):
//       wptr    : advances at the wclk edge with  winc && !wfull
//       wptr_q  : copy of wptr, one wclk edge later            ("one edge of its own clock")
//   read domain (rclk, async reset rrstn):
//       wq1,wq2 : two-flop synchroniser of wptr_q              ("two edges of the other clock")
//       rempty  = (rptr == wq2)                       -> rises right after the rclk edge that reads the last entry
//   symmetric for the read pointer:  rptr -> rptr_q (rclk) -> rq1 -> rq2 (wclk)
//       wfull   = (wptr - rq2 == DEPTH)               -> rises right after the wclk edge that writes the last free entry
//   Both flags are combinational functions of registers, so they only change right after a clock edge
//   of their own domain (or on that domain's reset).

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
    if (wenc)
        RAM_MEM[waddr] <= wdata;
end

always @(posedge rclk) begin
    if (renc)
        rdata <= RAM_MEM[raddr];
end

endmodule

module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16)(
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

    reg [AW:0] wptr, wptr_q, rq1, rq2;     // write domain registers (reset by wrstn)
    reg [AW:0] rptr, rptr_q, wq1, wq2;     // read domain registers  (reset by rrstn)

    assign wfull  = (wptr[AW] != rq2[AW]) && (wptr[AW-1:0] == rq2[AW-1:0]);
    assign rempty = (rptr == wq2);

    wire we = winc && !wfull;
    wire re = rinc && !rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wptr   <= {(AW+1){1'b0}};
            wptr_q <= {(AW+1){1'b0}};
            rq1    <= {(AW+1){1'b0}};
            rq2    <= {(AW+1){1'b0}};
        end else begin
            if (we) wptr <= wptr + 1'b1;
            wptr_q <= wptr;
            rq1    <= rptr_q;
            rq2    <= rq1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rptr   <= {(AW+1){1'b0}};
            rptr_q <= {(AW+1){1'b0}};
            wq1    <= {(AW+1){1'b0}};
            wq2    <= {(AW+1){1'b0}};
        end else begin
            if (re) rptr <= rptr + 1'b1;
            rptr_q <= rptr;
            wq1    <= wptr_q;
            wq2    <= wq1;
        end
    end

    Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(we), .waddr(wptr[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(re), .raddr(rptr[AW-1:0]), .rdata(rdata)
    );
endmodule
