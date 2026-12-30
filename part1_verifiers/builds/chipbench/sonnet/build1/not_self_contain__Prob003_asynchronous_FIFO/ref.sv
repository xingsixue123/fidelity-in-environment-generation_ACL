// Helper model.  GRAYREG: gray pointer sent to the other domain is registered (one extra own-clock edge).
//                FLAGREG: full/empty flags are registered (computed from the next pointer).
module Ref_afifo #(parameter WIDTH = 8, parameter DEPTH = 16, parameter GRAYREG = 1, parameter FLAGREG = 0) (
  input wclk, rclk, wrstn, rrstn, winc, rinc,
  input [WIDTH-1:0] wdata,
  output wfull, rempty,
  output reg [WIDTH-1:0] rdata
);
  localparam AW = $clog2(DEPTH);
  reg [AW:0] wbin, rbin;
  reg [AW:0] wgray_r, rgray_r;
  reg [AW:0] rp_s1, rp_s2, wp_s1, wp_s2;
  reg wfull_q, rempty_q;
  reg [WIDTH-1:0] mem [0:DEPTH-1];
  wire [AW:0] wgray_c = wbin ^ (wbin >> 1);
  wire [AW:0] rgray_c = rbin ^ (rbin >> 1);
  wire [AW:0] wptr_x = GRAYREG ? wgray_r : wgray_c;
  wire [AW:0] rptr_x = GRAYREG ? rgray_r : rgray_c;
  wire wfull_c  = (wgray_c == {~rp_s2[AW:AW-1], rp_s2[AW-2:0]});
  wire rempty_c = (rgray_c == wp_s2);
  assign wfull  = FLAGREG ? wfull_q : wfull_c;
  assign rempty = FLAGREG ? rempty_q : rempty_c;
  wire wen = winc && !wfull;
  wire ren = rinc && !rempty;
  wire [AW:0] wbin_n = wbin + (wen ? 1'b1 : 1'b0);
  wire [AW:0] rbin_n = rbin + (ren ? 1'b1 : 1'b0);
  wire [AW:0] wgray_n = wbin_n ^ (wbin_n >> 1);
  wire [AW:0] rgray_n = rbin_n ^ (rbin_n >> 1);
  always @(posedge wclk or negedge wrstn) begin
    if (!wrstn) begin
      wbin <= 0; wgray_r <= 0; rp_s1 <= 0; rp_s2 <= 0; wfull_q <= 1'b0;
    end else begin
      wbin <= wbin_n;
      wgray_r <= wgray_c;
      rp_s1 <= rptr_x; rp_s2 <= rp_s1;
      wfull_q <= (wgray_n == {~rp_s2[AW:AW-1], rp_s2[AW-2:0]});
      if (wen) mem[wbin[AW-1:0]] <= wdata;
    end
  end
  always @(posedge rclk or negedge rrstn) begin
    if (!rrstn) begin
      rbin <= 0; rgray_r <= 0; wp_s1 <= 0; wp_s2 <= 0; rempty_q <= 1'b1;
    end else begin
      rbin <= rbin_n;
      rgray_r <= rgray_c;
      wp_s1 <= wptr_x; wp_s2 <= wp_s1;
      rempty_q <= (rgray_n == wp_s2);
      if (ren) rdata <= mem[rbin[AW-1:0]];
    end
  end
endmodule

module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16) (
  input wclk, rclk, wrstn, rrstn, winc, rinc,
  input [WIDTH-1:0] wdata,
  output wfull, rempty,
  output [WIDTH-1:0] rdata
);
  // a pointer change reaches the other domain one own-clock edge plus two other-clock edges later;
  // wfull / rempty are updated right after the clock edge that changes the pointer
  Ref_afifo #(.WIDTH(WIDTH), .DEPTH(DEPTH), .GRAYREG(1), .FLAGREG(0)) u (
    .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
    .wfull(wfull), .rempty(rempty), .rdata(rdata));
endmodule
