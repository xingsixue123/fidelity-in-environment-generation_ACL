`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                // posedge at 5, 15, 25, ...

  reg rst, d1, d2, sel;
  wire o1_ref, o2_ref, o3_ref, o1_dut, o2_dut, o3_dut;

  RefModule u_ref (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1_ref), .out2(o2_ref), .out3(o3_ref));
  TopModule u_dut (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1_dut), .out2(o2_dut), .out3(o3_dut));

  function automatic bit mism(input [3:0] r, input [3:0] d);   // bits where r is X/Z are don't-care
    mism = 0;
    if (r !== d)
      for (int i = 0; i < 4; i++)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism({o1_ref, o2_ref, o3_ref}, {o1_dut, o2_dut, o3_dut})) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst=%b d1=%b d2=%b sel=%b ref out1/2/3=%b%b%b dut=%b%b%b",
                   $time, rst, d1, d2, sel, o1_ref, o2_ref, o3_ref, o1_dut, o2_dut, o3_dut);
      end
    end
  endtask
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // ---------------- stimulus ----------------
  // background random driver for d1/d2/sel (changes at posedge+2), switched on/off by drv_en; mode selects the distribution
  reg        drv_en = 0;
  integer    mode = 0;
  integer    sel_hold = 50;            // probability (%) that sel keeps its previous value
  integer    r;
  always @(posedge clk) begin
    #2;
    if (drv_en) begin
      r = $urandom % 100;
      case (mode)
        0: begin d1 = $urandom; d2 = $urandom; end                       // uniform
        1: begin d1 = (r < 15); d2 = (($urandom % 100) < 15); end         // mostly idle
        2: begin d1 = (r < 70); d2 = (($urandom % 100) < 10); end         // d1 heavy
        3: begin d1 = (r < 10); d2 = (($urandom % 100) < 70); end         // d2 heavy
        default: begin d1 = (r < 40); d2 = (($urandom % 100) < 40); end
      endcase
      if (($urandom % 100) >= sel_hold) sel = $urandom;
    end
  end

  // directed cycle (drv_en = 0): inputs applied at posedge+2
  task automatic cyc(input a, input b, input s);
    begin
      @(posedge clk); #2;
      d1 = a; d2 = b; sel = s;
    end
  endtask
  // reset is ASYNCHRONOUS ("at once, without waiting for a clock edge"): assert at posedge+off (off = 2 or 7), low for 5*m ns
  task automatic rst_pulse(input integer off, input integer m);
    begin
      @(posedge clk); #(off);
      rst = 0;
      #(5 * m);
      rst = 1;
    end
  endtask
  task automatic run(input integer n);
    repeat (n) @(posedge clk);
  endtask

  // sequences starting from the reset amount (0): coins, then idle
  task automatic seq3(input a0, input b0, input a1, input b1, input a2, input b2, input s);
    begin cyc(a0, b0, s); cyc(a1, b1, s); cyc(a2, b2, s); cyc(0, 0, s); cyc(0, 0, s); end
  endtask

  integer k, o, m, i, j, p;
  initial begin
    rst = 0; d1 = 0; d2 = 0; sel = 0;
    @(posedge clk); #1;
    chk_en = 1;
    @(posedge clk); @(posedge clk); #2;
    rst = 1;

    // ---- directed: all coin sequences up to the price, both beverages, both sel values held and toggling ----
    for (p = 0; p < 2; p++) begin
      // single-coin sequences of every length (0.5 yuan coins only)
      for (i = 1; i <= 7; i++) begin
        for (j = 0; j < i; j++) cyc(1, 0, p[0]);
        for (j = 0; j < 4; j++) cyc(0, 0, p[0]);
      end
      // 1 yuan coins only
      for (i = 1; i <= 4; i++) begin
        for (j = 0; j < i; j++) cyc(0, 1, p[0]);
        for (j = 0; j < 4; j++) cyc(0, 0, p[0]);
      end
      // both coins at once: only d1 counts
      for (i = 1; i <= 7; i++) begin
        for (j = 0; j < i; j++) cyc(1, 1, p[0]);
        for (j = 0; j < 4; j++) cyc(0, 0, p[0]);
      end
      // all mixes of three cycles (d1/d2/none each, with and without gaps) for both selections
      for (i = 0; i < 27; i++) begin
        seq3((i % 3) == 1, (i % 3) == 2, ((i / 3) % 3) == 1, ((i / 3) % 3) == 2, ((i / 9) % 3) == 1, ((i / 9) % 3) == 2, p[0]);
      end
    end
    // select toggling every cycle while coins come in; sel switches exactly when the amount crosses a price
    for (i = 0; i < 400; i++) begin
      cyc(($urandom % 3) != 0, ($urandom % 5) == 0, i[0]);
    end
    for (k = 0; k < 40; k++) begin
      cyc(1, 0, 0); cyc(1, 0, 1); cyc(1, 0, 0); cyc(0, 1, 1); cyc(1, 0, 1); cyc(1, 0, 0); cyc(0, 0, k[0]); cyc(0, 0, ~k[0]); cyc(1, 1, k[1]);
      cyc(0, 1, 0); cyc(0, 1, 1); cyc(0, 1, 0); cyc(0, 1, 1); cyc(0, 0, 0); cyc(0, 0, 1);
    end

    // ---- constrained random, several input distributions / sel stickiness ----
    drv_en = 1;
    for (k = 0; k < 160; k++) begin
      mode = k % 5;
      sel_hold = (k % 3 == 0) ? 95 : (k % 3 == 1) ? 50 : 0;
      run(50 + ($urandom % 100));
    end

    // ---- asynchronous reset: every phase, both assertion offsets, pulses without any clock edge inside (m = 1 from +2) ----
    for (k = 0; k < 24; k++) begin
      mode = k % 5;
      sel_hold = (k % 2) ? 90 : 40;
      for (o = 0; o < 2; o++) begin
        for (m = 1; m <= 5; m++) begin
          run(3 + (k % 7));                               // let some amount accumulate
          rst_pulse((o == 0) ? 2 : 7, (m == 5) ? 6 : m);
          run(2 + ($urandom % 6));
        end
      end
    end
    // long resets while inputs keep toggling (outputs and amount must stay 0), then random run
    for (k = 0; k < 8; k++) begin
      mode = 0; sel_hold = 30;
      run(5 + k);
      rst_pulse(2 + 5 * (k % 2), 4 + 4 * k);
      run(10);
    end
    // random reset pulses
    mode = 4; sel_hold = 60;
    for (k = 0; k < 250; k++) begin
      mode = $urandom % 5;
      run(1 + ($urandom % 12));
      rst_pulse(($urandom % 2) ? 2 : 7, 1 + ($urandom % 8));
      run($urandom % 4);
    end
    drv_en = 0;
    cyc(0, 0, 0); cyc(0, 0, 0);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
