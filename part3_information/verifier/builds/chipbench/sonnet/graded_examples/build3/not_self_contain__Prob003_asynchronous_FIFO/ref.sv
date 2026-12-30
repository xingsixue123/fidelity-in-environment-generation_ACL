// Reference asynchronous FIFO (defaults WIDTH=8, DEPTH=16; DEPTH a power of two), two independent clocks.
//
//  write domain (wclk, wrstn)                         read domain (rclk, rrstn)
//   wbin  : live write pointer (+wrap bit)             rbin  : live read pointer (+wrap bit)
//   wq    : wbin registered once more by wclk          rq    : rbin registered once more by rclk
//   rs1,rs2: rq through two wclk flip-flops            ws1,ws2: wq through two rclk flip-flops
//   wfull  = (wbin - rs2) == DEPTH                     rempty = (rbin == ws2)
//
// => a pointer change reaches the other domain "one edge of its own clock plus two edges of the other clock"
//    later; wfull rises right after the wclk edge that writes the last free entry (as seen through the delayed
//    read pointer), rempty rises right after the rclk edge that reads the last stored entry.
// Writes are accepted at a wclk edge iff winc && !wfull, reads at an rclk edge iff rinc && !rempty.
// rdata is the registered read port of the dual-port RAM (updates only on an accepted read edge, else holds).
// wrstn / rrstn: asynchronous active-low resets, each clearing the registers of its own domain
// (pointers, registered pointer copy, synchronizers that are clocked by that domain's clock).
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

  reg [AW:0] wbin, wq, rs1, rs2;     // write domain registers
  reg [AW:0] rbin, rq, ws1, ws2;     // read domain registers
  reg [WIDTH-1:0] mem [0:DEPTH-1];
  reg [WIDTH-1:0] rdata_q;

  wire [AW:0] wlevel = wbin - rs2;   // writes minus (delayed) reads
  assign wfull  = (wlevel == DEPTH);
  assign rempty = (rbin == ws2);

  wire wenc = winc & ~wfull;
  wire renc = rinc & ~rempty;

  always @(posedge wclk or negedge wrstn) begin
    if (!wrstn) begin
      wbin <= {(AW+1){1'b0}};
      wq   <= {(AW+1){1'b0}};
      rs1  <= {(AW+1){1'b0}};
      rs2  <= {(AW+1){1'b0}};
    end else begin
      if (wenc) begin
        mem[wbin[AW-1:0]] <= wdata;
        wbin <= wbin + 1'b1;
      end
      wq  <= wbin;
      rs1 <= rq;
      rs2 <= rs1;
    end
  end

  always @(posedge rclk or negedge rrstn) begin
    if (!rrstn) begin
      rbin <= {(AW+1){1'b0}};
      rq   <= {(AW+1){1'b0}};
      ws1  <= {(AW+1){1'b0}};
      ws2  <= {(AW+1){1'b0}};
    end else begin
      if (renc) begin
        rdata_q <= mem[rbin[AW-1:0]];
        rbin <= rbin + 1'b1;
      end
      rq  <= rbin;
      ws1 <= wq;
      ws2 <= ws1;
    end
  end

  assign rdata = rdata_q;
endmodule
