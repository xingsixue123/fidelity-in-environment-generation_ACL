// Reference model: asynchronous FIFO, two clock domains, binary pointers (one extra wrap bit),
// every pointer crosses to the other domain through one own-clock register stage and a 2-flop synchroniser.
module Ref_dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
  input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
  input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
  reg [WIDTH-1:0] cells [0:DEPTH-1];
  always @(posedge wclk) if (wenc) cells[waddr] <= wdata;
  always @(posedge rclk) if (renc) rdata <= cells[raddr];
endmodule

module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16)(
  input wclk, input rclk, input wrstn, input rrstn, input winc, input rinc,
  input [WIDTH-1:0] wdata,
  output wfull, output rempty, output [WIDTH-1:0] rdata);

  localparam AW = $clog2(DEPTH);

  // ---- write domain (wclk / wrstn)
  reg [AW:0] wr_ptr;        // write pointer
  reg [AW:0] wr_ptr_q;      // its registered copy that is sent to the read domain
  reg [AW:0] rd_in_w1, rd_in_w2;   // read pointer as seen by the write domain (2-flop synchroniser)
  // ---- read domain (rclk / rrstn)
  reg [AW:0] rd_ptr;
  reg [AW:0] rd_ptr_q;
  reg [AW:0] wr_in_r1, wr_in_r2;   // write pointer as seen by the read domain

  // full: same address bits, opposite wrap bit
  assign wfull  = ((wr_ptr ^ rd_in_w2) == (1 << AW));
  assign rempty = (rd_ptr == wr_in_r2);

  wire wr_ok = winc & ~wfull;
  wire rd_ok = rinc & ~rempty;

  always @(posedge wclk or negedge wrstn) begin
    if (!wrstn) begin
      wr_ptr <= 0; wr_ptr_q <= 0; rd_in_w1 <= 0; rd_in_w2 <= 0;
    end else begin
      if (wr_ok) wr_ptr <= wr_ptr + 1'b1;
      wr_ptr_q <= wr_ptr;
      rd_in_w1 <= rd_ptr_q;
      rd_in_w2 <= rd_in_w1;
    end
  end

  always @(posedge rclk or negedge rrstn) begin
    if (!rrstn) begin
      rd_ptr <= 0; rd_ptr_q <= 0; wr_in_r1 <= 0; wr_in_r2 <= 0;
    end else begin
      if (rd_ok) rd_ptr <= rd_ptr + 1'b1;
      rd_ptr_q <= rd_ptr;
      wr_in_r1 <= wr_ptr_q;
      wr_in_r2 <= wr_in_r1;
    end
  end

  Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
    .wclk(wclk), .wenc(wr_ok), .waddr(wr_ptr[AW-1:0]), .wdata(wdata),
    .rclk(rclk), .renc(rd_ok), .raddr(rd_ptr[AW-1:0]), .rdata(rdata));
endmodule
