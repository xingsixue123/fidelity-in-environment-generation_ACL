// Reference model: asynchronous FIFO, Gray-coded pointers, 2-flop synchronizers,
// flags are combinational compares of own pointer vs. synchronized remote pointer.
module Ref_dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
  input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
  input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
  reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
  always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
  always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16)(
  input  wclk, input rclk, input wrstn, input rrstn,
  input  winc, input rinc,
  input  [WIDTH-1:0] wdata,
  output wfull, output rempty,
  output [WIDTH-1:0] rdata);

  localparam AW = $clog2(DEPTH);
  reg  [AW:0] wbin, rbin;
  wire [AW:0] wgray = wbin ^ (wbin >> 1);
  wire [AW:0] rgray = rbin ^ (rbin >> 1);
  reg  [AW:0] rg_s1, rg_s2;   // read pointer synchronized into wclk domain
  reg  [AW:0] wg_s1, wg_s2;   // write pointer synchronized into rclk domain

  assign wfull  = (wgray == {~rg_s2[AW:AW-1], rg_s2[AW-2:0]});
  assign rempty = (rgray == wg_s2);

  wire wen = winc & ~wfull;
  wire ren = rinc & ~rempty;

  always @(posedge wclk or negedge wrstn)
    if (!wrstn) begin wbin <= 0; rg_s1 <= 0; rg_s2 <= 0; end
    else begin
      if (wen) wbin <= wbin + 1'b1;
      rg_s1 <= rgray; rg_s2 <= rg_s1;
    end

  always @(posedge rclk or negedge rrstn)
    if (!rrstn) begin rbin <= 0; wg_s1 <= 0; wg_s2 <= 0; end
    else begin
      if (ren) rbin <= rbin + 1'b1;
      wg_s1 <= wgray; wg_s2 <= wg_s1;
    end

  Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ram (
    .wclk(wclk), .wenc(wen), .waddr(wbin[AW-1:0]), .wdata(wdata),
    .rclk(rclk), .renc(ren), .raddr(rbin[AW-1:0]), .rdata(rdata));
endmodule
