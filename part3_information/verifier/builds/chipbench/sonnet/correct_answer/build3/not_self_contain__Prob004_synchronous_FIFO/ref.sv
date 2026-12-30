// Reference model: synchronous FIFO, occupancy-counter style.
module Ref_dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
  input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
  input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
  reg [WIDTH-1:0] cells [0:DEPTH-1];
  always @(posedge wclk) if (wenc) cells[waddr] <= wdata;
  always @(posedge rclk) if (renc) rdata <= cells[raddr];
endmodule

module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16)(
  input clk, input rst_n, input winc, input rinc, input [WIDTH-1:0] wdata,
  output wfull, output rempty, output [WIDTH-1:0] rdata);

  localparam AW = $clog2(DEPTH);
  reg [AW-1:0] wr_idx, rd_idx;
  reg [AW:0]   fill;                       // number of stored entries

  assign wfull  = (fill == DEPTH);
  assign rempty = (fill == 0);

  wire do_wr = winc & ~wfull;              // write accepted
  wire do_rd = rinc & ~rempty;             // read accepted

  Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
    .wclk(clk), .wenc(do_wr), .waddr(wr_idx), .wdata(wdata),
    .rclk(clk), .renc(do_rd), .raddr(rd_idx), .rdata(rdata));

  always @(posedge clk) begin
    if (!rst_n) begin
      wr_idx <= 0; rd_idx <= 0; fill <= 0;
    end else begin
      if (do_wr) wr_idx <= (wr_idx == DEPTH-1) ? {AW{1'b0}} : wr_idx + 1'b1;
      if (do_rd) rd_idx <= (rd_idx == DEPTH-1) ? {AW{1'b0}} : rd_idx + 1'b1;
      fill <= fill + do_wr - do_rd;
    end
  end
endmodule
