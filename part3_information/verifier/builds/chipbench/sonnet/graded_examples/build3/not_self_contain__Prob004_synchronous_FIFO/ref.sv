// Reference synchronous FIFO (default WIDTH=8, DEPTH=16, DEPTH a power of two).
//  * pointers carry one extra wrap bit; fill level = wptr - rptr (0..DEPTH)
//  * wfull  = (level == DEPTH), rempty = (level == 0): combinational from the registered pointers, i.e.
//    wfull rises right after the clock edge that writes the last free entry, rempty right after the edge
//    that reads the last stored entry (and they fall right after the edge that frees / fills an entry)
//  * write accepted at a clock edge iff winc && !wfull ; read accepted iff rinc && !rempty
//    (simultaneous read and write are both performed when neither flag blocks it)
//  * rdata is the registered read port of a dual-port RAM: rdata <= mem[raddr] on an accepted read edge, otherwise holds
//  * rst_n: asynchronous, active low; clears the pointers (empty, not full). The RAM data output is not reset.
module RefModule #(
  parameter WIDTH = 8,
  parameter DEPTH = 16
)(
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

  reg  [AW:0]       wptr, rptr;
  reg  [WIDTH-1:0]  mem [0:DEPTH-1];
  reg  [WIDTH-1:0]  rdata_q;

  wire [AW:0] level = wptr - rptr;
  assign wfull  = (level == DEPTH);
  assign rempty = (level == 0);

  wire wenc = winc & ~wfull;
  wire renc = rinc & ~rempty;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wptr <= {(AW+1){1'b0}};
      rptr <= {(AW+1){1'b0}};
    end else begin
      if (wenc) begin
        mem[wptr[AW-1:0]] <= wdata;
        wptr <= wptr + 1'b1;
      end
      if (renc) begin
        rdata_q <= mem[rptr[AW-1:0]];
        rptr <= rptr + 1'b1;
      end
    end
  end

  assign rdata = rdata_q;
endmodule
