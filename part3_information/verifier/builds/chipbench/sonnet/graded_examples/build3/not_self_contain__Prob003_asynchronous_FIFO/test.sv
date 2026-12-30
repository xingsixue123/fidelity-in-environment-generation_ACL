`timescale 1ns/10ps
// Testbench for the asynchronous FIFO (WIDTH=8, DEPTH=16, wclk/rclk independent, async active-low resets).
//
// Several independent scenarios (Tb_scen) run in parallel, each with its own clock periods/phases:
//   * all clock periods are even and wclk posedges fall on ODD ns, rclk posedges on EVEN ns, so the two
//     clocks never have simultaneous edges (no zero-delay clock-domain-crossing race for any coding style);
//   * inputs change 1 ns after the own-domain posedge; resets change at x.25 ns (never on an edge);
//   * outputs (wfull, rempty, rdata) are compared every ns at x.75 (i.e. between all events), so flag
//     rise/fall latency (own edge + two other-domain edges) is checked exactly, as is the asynchronous reset;
//   * rdata is only compared once a read has been accepted since the last reset (value after reset unspecified).
// Both resets are always asserted/released together (reset skew between the domains is not specified).

// Memory supplied by the environment (given verbatim in the task statement; candidates must not define it).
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

module Tb_scen #(
  parameter TW   = 10,     // wclk period (even)
  parameter OW   = 5,      // first wclk posedge time (odd)
  parameter TR   = 14,     // rclk period (even)
  parameter ORR  = 8,      // first rclk posedge time (even)
  parameter SEED = 32'h1234_5678,
  parameter NPH  = 260     // random-traffic phase length in cycles of the slower clock
)(
  output reg        done,
  output reg [31:0] errors,
  output reg [31:0] samples
);
  localparam W = 8;
  localparam DEPTH_TB = 16;
  localparam MAXT = (TW > TR) ? TW : TR;

  reg wclk = 1'b0, rclk = 1'b0;
  initial begin #OW; forever begin wclk = 1'b1; #(TW/2); wclk = 1'b0; #(TW - TW/2); end end
  initial begin #ORR; forever begin rclk = 1'b1; #(TR/2); rclk = 1'b0; #(TR - TR/2); end end

  reg          wrstn, rrstn;
  reg          winc, rinc;
  reg  [W-1:0] wdata;
  wire         wfull_ref, rempty_ref, wfull_dut, rempty_dut;
  wire [W-1:0] rdata_ref, rdata_dut;

  RefModule u_ref (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                   .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule u_dut (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                   .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

  // ---------------------------------------------------------------- checking
  reg rd_valid;
  initial rd_valid = 1'b0;
  always @(negedge rrstn) rd_valid <= 1'b0;
  always @(posedge rclk) if (rrstn === 1'b1 && rinc === 1'b1 && rempty_ref === 1'b0) rd_valid <= 1'b1;

  function automatic bit same(input [W+1:0] r, input [W+1:0] d);
    integer i;
    begin
      if (^r !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < W+2; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  reg [W+1:0] rr, dd;
  task automatic check;
    begin
      samples = samples + 1;
      rr = {wfull_ref, rempty_ref, rdata_ref};
      dd = {wfull_dut, rempty_dut, rdata_dut};
      if (!rd_valid) rr[W-1:0] = {W{1'bx}};
      if (!same(rr, dd)) begin
        errors = errors + 1;
        if (errors <= 5)
          $display("MISMATCH(TW=%0d,TR=%0d) t=%0t wrstn=%b rrstn=%b winc=%b rinc=%b | ref full=%b empty=%b rdata=%h | dut full=%b empty=%b rdata=%h",
                   TW, TR, $time, wrstn, rrstn, winc, rinc, wfull_ref, rempty_ref, rdata_ref, wfull_dut, rempty_dut, rdata_dut);
      end
    end
  endtask

  initial begin
    errors = 0; samples = 0;
    #0.75;
    forever begin
      check;
      #1;
    end
  end

  // ---------------------------------------------------------------- traffic generators
  reg [31:0] seedw, seedr, seedm;
  integer pw, pr;                 // probability (x/16) of winc / rinc in the current phase
  reg [31:0] xw, xr;

  initial begin
    seedw = SEED ^ 32'h0000_00A5; seedr = SEED ^ 32'h5A00_0000; seedm = SEED;
    pw = 0; pr = 0;
    winc = 1'b0; rinc = 1'b0; wdata = 8'h00;
  end

  always @(posedge wclk) begin
    #1;
    xw = $random(seedw);
    winc  = (xw[3:0] < pw);
    wdata = (xw[12:8] == 5'd0) ? 8'h00 : (xw[12:8] == 5'd1) ? 8'hFF : xw[23:16];
  end
  always @(posedge rclk) begin
    #1;
    xr = $random(seedr);
    rinc = (xr[3:0] < pr);
  end

  // ---------------------------------------------------------------- master sequencer
  integer k, n, ph, hold;
  reg [31:0] rm;

  // run a traffic phase of n slower-clock cycles
  task automatic phase(input integer p_w, input integer p_r, input integer ncyc);
    begin
      pw = p_w; pr = p_r;
      #(ncyc * MAXT);
    end
  endtask

  // both resets asserted at x.25 ns, `ph` ns after a wclk posedge, held for `hold` ns, then released
  task automatic do_reset(input integer after_ns, input integer hold_ns);
    begin
      @(posedge wclk);
      #(after_ns + 0.25);
      wrstn = 1'b0; rrstn = 1'b0;
      #(hold_ns);
      wrstn = 1'b1; rrstn = 1'b1;
    end
  endtask

  initial begin
    done = 1'b0;
    wrstn = 1'b1; rrstn = 1'b1;
    #0.25;
    wrstn = 1'b0; rrstn = 1'b0;                 // asynchronous assertion from the very start
    pw = 16; pr = 16;                            // inputs active during reset (must be ignored)
    #(3 * MAXT);
    wrstn = 1'b1; rrstn = 1'b1;                  // release between edges
    pw = 0; pr = 0;
    #(4 * MAXT);

    // reads on an empty FIFO must be ignored
    phase(0, 16, 6);
    // idle
    phase(0, 0, 3);
    // fill to full and keep writing (ignored); reads idle
    phase(16, 0, 8);
    phase(16, 0, 4);
    // drain completely and keep reading (ignored)
    phase(0, 16, 14);
    phase(0, 16, 4);
    phase(0, 0, 3);
    // fill again, a bit more slowly, then drain again (pointer wrap)
    phase(12, 0, 10);
    phase(0, 12, 14);
    phase(0, 0, 3);
    // simultaneous full-rate traffic, then balanced / unbalanced random traffic
    phase(16, 16, NPH / 2);
    phase(8, 8, NPH);
    phase(14, 3, NPH);
    phase(3, 14, NPH);
    phase(16, 6, NPH);
    phase(6, 16, NPH);
    // rate-balanced traffic so that the FIFO hovers around mid/near full/near empty
    phase((TW <= TR) ? 15 : (16 * TR / TW), (TW <= TR) ? (16 * TW / TR) : 15, NPH);
    phase((TW <= TR) ? 16 : (16 * TR / TW + 1), (TW <= TR) ? (16 * TW / TR + 1) : 16, NPH);
    phase((TW <= TR) ? 10 : (10 * TR / TW), (TW <= TR) ? (10 * TW / TR) : 10, NPH);
    phase(1, 1, NPH / 4);
    phase(16, 16, NPH / 2);

    // -------- resets in the middle of operation (different states in flight, different phases)
    for (k = 0; k < 14; k = k + 1) begin
      rm = $random(seedm);
      case (k % 4)
        0: begin pw = 16; pr = 0;  end     // reset while full
        1: begin pw = 0;  pr = 16; end     // reset while (nearly) empty / draining
        2: begin pw = 9;  pr = 7;  end     // reset with data in flight in the pointer pipelines
        default: begin pw = 16; pr = 16; end
      endcase
      #((6 + rm[3:0]) * MAXT);
      ph   = 1 + rm[15:8] % (TW - 1);
      hold = 2 * MAXT + rm[23:16] % MAXT;
      if (k % 7 == 5) hold = 1 + rm[18:16] % 2;                 // very short pulse (usually no clock edge inside)
      do_reset(ph, hold);
      // after reset: use the FIFO immediately
      pw = 16; pr = 16; #(3 * MAXT);
      pw = 10; pr = 10; #(5 * MAXT);
      pw = 16; pr = 0;  #(3 * MAXT);
      pw = 0;  pr = 16; #(5 * MAXT);
    end
    // reset when full, long hold, then check fill/drain from scratch
    pw = 16; pr = 0; #(24 * MAXT);
    do_reset(2, 3 * MAXT);
    phase(16, 0, 10);
    phase(0, 16, 16);

    // -------- final random run with reset events scattered
    for (k = 0; k < 10; k = k + 1) begin
      rm = $random(seedm);
      pw = 2 + rm[3:0]; pr = 2 + rm[7:4];
      #((20 + rm[11:8]) * MAXT);
      ph = 1 + rm[19:12] % (TW - 1);
      do_reset(ph, MAXT + rm[27:24]);
    end
    phase(16, 8, NPH / 2);
    phase(8, 16, NPH / 2);
    phase(0, 0, 4);
    done = 1'b1;
  end
endmodule

module tb;
  localparam NS = 8;
  wire [NS-1:0]  done;
  wire [31:0]    err [0:NS-1];
  wire [31:0]    smp [0:NS-1];

  //            TW  OW  TR  ORR   seed                 phase length
  Tb_scen #(10,  5, 14,  8, 32'h1111_0001, 200) s0 (done[0], err[0], smp[0]);
  Tb_scen #(14,  7, 10,  4, 32'h2222_0002, 200) s1 (done[1], err[1], smp[1]);
  Tb_scen #( 6,  3, 22, 10, 32'h3333_0003, 200) s2 (done[2], err[2], smp[2]);
  Tb_scen #(22, 11,  6,  2, 32'h4444_0004, 200) s3 (done[3], err[3], smp[3]);
  Tb_scen #(10,  5, 10,  8, 32'h5555_0005, 200) s4 (done[4], err[4], smp[4]);
  Tb_scen #(12,  1, 10,  6, 32'h6666_0006, 200) s5 (done[5], err[5], smp[5]);
  Tb_scen #(10,  9, 12,  2, 32'h7777_0007, 200) s6 (done[6], err[6], smp[6]);
  Tb_scen #( 8,  3,  4,  2, 32'h8888_0008, 200) s7 (done[7], err[7], smp[7]);

  integer total_err, total_smp, i;
  initial begin
    wait (&done);
    #20;
    $finish;
  end

  initial begin
    #20_000_000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    total_err = 0; total_smp = 0;
    for (i = 0; i < NS; i = i + 1) begin
      total_err = total_err + err[i];
      total_smp = total_smp + smp[i];
    end
    $display("Mismatches: %0d in %0d samples", total_err, total_smp);
  end
endmodule
