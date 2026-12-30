`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg         rst_n;
  reg  [9:0]  money;
  reg         set, boost;
  wire [9:0]  remain_ref, remain_dut;
  wire        yellow_ref, yellow_dut, red_ref, red_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                   .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                   .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

  function automatic bit mism(input [63:0] r, input [63:0] d);
    mism = 0;
    if (r !== d) begin
      if ((^r) !== 1'bx) mism = 1;
      else
        for (int i = 0; i < 64; i++)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism({remain_ref, yellow_ref, red_ref}, {remain_dut, yellow_dut, red_dut})) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b set=%b money=%0d boost=%b remain ref=%0d dut=%0d yellow ref=%b dut=%b red ref=%b dut=%b",
                   $time, rst_n, set, money, boost, remain_ref, remain_dut, yellow_ref, yellow_dut, red_ref, red_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9. Inputs change only at +2 / +4 / +7.
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // One clock cycle: sets the inputs seen by the NEXT posedge.
  //   rt: when rst_n changes: 0 -> posedge+2, 1 -> +4, 2 -> +7, 3 -> low pulse from +2 to +7 (async reset, no clock edge inside)
  //   late: set/money/boost show random garbage from +2 until +7 and take their real values only at +7
  // money is clipped so that remain+money <= 1023 (overflow behaviour is not specified); remain_ref is the pre-edge value here.
  task automatic cyc(input rn, input s, input [9:0] mo, input bo, input integer rt, input late);
    reg [10:0] room;
    reg [9:0]  mo2;
    begin
      room = 11'd1023 - remain_ref;
      mo2  = mo;
      if (s && mo > room[9:0]) mo2 = room[9:0];
      @(posedge clk); #2;
      room = 11'd1023 - remain_ref;
      mo2  = mo;
      if (s && mo > room[9:0]) mo2 = room[9:0];
      if (late) begin set = $urandom; money = $urandom; boost = $urandom; end
      else begin set = s; money = mo2; boost = bo; end
      if (rt == 0) rst_n = rn;
      if (rt == 3) rst_n = 0;
      #2;
      if (rt == 1) rst_n = rn;
      #3;
      set = s; money = mo2; boost = bo;
      if (rt == 2) rst_n = rn;
      if (rt == 3) rst_n = 1;
    end
  endtask

  // plain cycle (no reset event), random timing class / early-late
  task automatic go(input s, input [9:0] mo, input bo);
    cyc(1, s, mo, bo, $urandom % 3, $urandom);
  endtask

  // len>=1: len clock edges with rst_n low (random inputs); len==0: async pulse with no edge inside
  task automatic do_reset(input integer len, input integer rt);
    begin
      if (len == 0) cyc(1, $urandom, $urandom, $urandom, 3, 0);
      else for (int j = 0; j < len; j++) cyc(0, $urandom, $urandom, $urandom, (j == 0) ? rt : 0, $urandom);
    end
  endtask

  // random value with a useful distribution
  function automatic [9:0] rmoney(input integer kind);
    integer r;
    begin
      r = $urandom % 16;
      case (kind)
        0: rmoney = $urandom % 12;
        1: rmoney = $urandom % 40;
        2: rmoney = $urandom;
        default: begin
          if (r < 6) rmoney = $urandom % 12;
          else if (r < 11) rmoney = $urandom % 64;
          else if (r < 14) rmoney = $urandom % 300;
          else rmoney = $urandom;
        end
      endcase
    end
  endfunction

  // random phase. pset/pboost/prst in per mille, mk = money kind
  task automatic rnd(input integer n, input integer pset, input integer pboost, input integer prst, input integer mk);
    integer k;
    begin
      for (k = 0; k < n; k++) begin
        if (($urandom % 1000) < prst) do_reset($urandom % 4, $urandom % 3);
        go(($urandom % 1000) < pset, rmoney(mk), ($urandom % 1000) < pboost);
      end
    end
  endtask

  integer v, i, m;
  initial begin
    rst_n = 1; money = 0; set = 0; boost = 0;
    do_reset(3, 0);
    chk_en = 1;
    // after reset: remain = 0 -> red rises after the first edge (normal and boost), remain stays 0
    for (i = 0; i < 4; i++) go(0, 0, 0);
    for (i = 0; i < 4; i++) go(0, 0, 1);
    // charge and run down: every start value 0..45, in normal / boost / alternating mode (covers all thresholds around 0,1,2,9,10)
    for (v = 0; v <= 45; v++) begin
      for (m = 0; m < 4; m++) begin
        do_reset(1 + (v % 2), (v + m) % 3);
        go(1, v, m[0]);                                   // charge v (boost bit is ignored while charging)
        for (i = 0; i < v / (1 + (m == 1)) + 5; i++)
          go(0, $urandom, (m == 0) ? 0 : (m == 1) ? 1 : (m == 2) ? i[0] : ~i[0]);
      end
    end
    // charging has priority: set with money=0 does not deduct, set every cycle
    do_reset(1, 0);
    go(1, 20, 0);
    for (i = 0; i < 6; i++) go(1, 0, i[0]);
    for (i = 0; i < 6; i++) go(0, 0, 0);
    go(1, 0, 1); go(1, 1, 1); go(1, 1, 0); go(1, 2, 1); go(0, 0, 1); go(0, 0, 1);
    // recharge during play at every level: charge when remain is 0,1,2,9,10,11
    for (v = 0; v < 12; v++) begin
      do_reset(1, 0);
      go(1, 12, 0);
      for (i = 0; i < 12 - v; i++) go(0, 0, 0);
      go(1, v, v[0]);
      for (i = 0; i < 20; i++) go(0, 0, v[1]);
    end
    // big values: 10-bit remain (no truncation), charge up to the maximum, run down in both modes
    do_reset(1, 0);
    go(1, 10'd600, 0); go(1, 10'd400, 0); go(1, 10'd23, 1);          // exactly 1023
    for (i = 0; i < 20; i++) go(0, 0, i[2]);
    go(1, 10'd1, 0);                                                   // would overflow: clipped to 0 added
    for (i = 0; i < 700; i++) go(0, 0, 1);
    do_reset(1, 1);
    go(1, 10'd255, 0); go(1, 10'd1, 0); go(1, 10'd256, 1); go(1, 10'd255, 1);
    for (i = 0; i < 300; i++) go(0, 0, i[0] & i[3]);
    do_reset(1, 2);
    go(1, 10'd511, 0); go(1, 10'd512, 0);
    for (i = 0; i < 600; i++) go(0, 0, (i % 7) < 5);
    // reset while charged / while red / while yellow
    for (v = 0; v < 24; v++) begin
      do_reset(1, 0);
      go(1, 10'd24, v[0]);
      for (i = 0; i < v; i++) go(0, 0, v[1]);
      do_reset(1 + (v % 3), v % 3);
      for (i = 0; i < 6; i++) go(0, 0, i[0]);
      go(1, 5, 0);
      do_reset(0, 0);
      for (i = 0; i < 8; i++) go(0, 0, 0);
    end
    // random phases (different charging rates / boost rates / money sizes / reset rates)
    rnd(1500, 120, 500, 0, 0);
    rnd(1500, 60, 300, 20, 1);
    rnd(1500, 30, 700, 10, 3);
    rnd(1500, 250, 500, 5, 0);
    rnd(1500, 15, 900, 5, 3);
    rnd(1500, 15, 50, 5, 3);
    rnd(1500, 500, 500, 30, 1);
    rnd(2500, 8, 500, 2, 2);
    rnd(2500, 100, 500, 4, 3);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
