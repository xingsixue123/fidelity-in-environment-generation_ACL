`timescale 1ns/1ps
`default_nettype wire
module tb;
  // clock: period 10 ns, posedge at t = 5, 15, 25, ...
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst_n, set;
  reg  [3:0] set_num;
  wire       zero_ref, zero_dut;
  wire [3:0] num_ref, num_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(num_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(num_dut));

  function automatic bit mism(input [4:0] r, input [4:0] d);
    mism = 0;
    for (int i = 0; i < 5; i++)
      if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism({zero_ref, num_ref}, {zero_dut, num_dut})) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b set=%b set_num=%0d  zero ref=%b dut=%b  number ref=%0d dut=%0d",
                                   $time, rst_n, set, set_num, zero_ref, zero_dut, num_ref, num_dut);
      end
    end
  endtask
  // sample 6x per cycle, away from edges / input changes (inputs change at +2 and +7): posedge+1,+3,+4,+6,+8,+9
  always @(posedge clk) begin
    #1 compare; #2 compare; #1 compare; #2 compare; #2 compare; #1 compare;
  end

  // one cycle: (rst_n,set,set_num) = (r1,s1,n1) at posedge+2, = (r2,s2,n2) at posedge+7
  task automatic step2(input r1, input s1, input [3:0] n1, input r2, input s2, input [3:0] n2);
    begin
      @(posedge clk); #2;
      rst_n = r1; set = s1; set_num = n1;
      #5;
      rst_n = r2; set = s2; set_num = n2;
    end
  endtask
  task automatic step(input r, input s, input [3:0] n);
    step2(r, s, n, r, s, n);
  endtask
  task automatic count_n(input integer n);          // free-running, set low (set_num noise)
    repeat (n) step(1, 0, $urandom);
  endtask
  task automatic setv(input [3:0] v);               // one cycle with set high
    step(1, 1, v);
  endtask
  // reset events: 0 low from +7 over one edge; 1 glitch +2..+7 (no edge); 2 low from +7 until +2 of next cycle;
  //               3 low from +2 for n+1 edges; 4 low from +7 for n more cycles.   s / v = set, set_num used meanwhile
  task automatic rst_event(input integer kind, input integer n, input s, input [3:0] v);
    begin
      case (kind)
        0: begin step2(1, s, v, 0, s, v); step2(0, s, v, 1, s, v); end
        1: step2(0, s, v, 1, s, v);
        2: begin step2(1, s, v, 0, s, v); step2(1, s, v, 1, s, v); end
        3: begin step(0, s, v); repeat (n) step(0, s, v); end
        default: begin step2(1, s, v, 0, s, v); repeat (n) step(0, s, v); end
      endcase
    end
  endtask

  // random phase: p_set = percent of cycles with set high, p_rst = per mille chance of a reset event per cycle
  task automatic rand_phase(input integer n, input integer p_set, input integer p_rst);
    integer k;
    reg s1, s2;
    reg [3:0] n1, n2;
    begin
      for (k = 0; k < n; k++) begin
        s1 = (($urandom % 100) < p_set);
        n1 = (($urandom % 4) == 0) ? (($urandom % 2) ? 4'd0 : 4'd15) : $urandom;   // bias to the corner values 0 and F
        if (($urandom % 4) == 0) begin s2 = (($urandom % 100) < p_set); n2 = $urandom; end else begin s2 = s1; n2 = n1; end
        if (($urandom % 1000) < p_rst) rst_event($urandom % 5, $urandom % 4, s1, n1);
        else step2(1, s1, n1, 1, s2, n2);
      end
    end
  endtask

  integer i, j, v, m;
  initial begin
    rst_n = 0; set = 0; set_num = 0;
    step(0, 0, 0); step(0, 0, 0); step(0, 1, 9);
    chk_en = 1;
    step(0, 0, 0);

    // --- plain counting: first edge after reset releases zero, then 0,1,..,F,0,... (2.5 wraps)
    count_n(40);
    // --- reset again and start counting with set at the very first edge
    rst_event(3, 1, 0, 0); setv(4'd5); count_n(20);
    rst_event(3, 0, 0, 0); setv(4'd0); count_n(20);
    rst_event(3, 0, 1, 4'd7); setv(4'd15); count_n(20);
    // set held several cycles (set_num changing / constant)
    for (i = 0; i < 6; i++) setv(i * 3);
    count_n(18);
    for (i = 0; i < 6; i++) setv(4'd0);
    count_n(18);
    for (i = 0; i < 6; i++) setv(4'd9);
    count_n(18);
    for (i = 0; i < 5; i++) setv(4'd15);
    count_n(5);
    // --- exhaustive: from reset, count k cycles, then set v for 1 cycle, then count on; all 16 x 16 combinations
    for (i = 0; i < 16; i++) begin
      for (v = 0; v < 16; v++) begin
        rst_event(3, 0, 0, 0);
        count_n(i);
        setv(v[3:0]);
        count_n(4 + (v % 3));
      end
    end
    // --- set for two consecutive cycles with different values, and set sandwiched
    for (i = 0; i < 16; i++) begin
      rst_event(3, 0, 0, 0);
      count_n(i);
      setv(i[3:0] + 4'd3); setv(i[3:0] + 4'd9); count_n(3);
    end
    // --- reset hits: when set is high, when counter is 0 / F, mid-cycle glitch, with zero == 1 and number != 0
    for (m = 0; m < 5; m++) begin
      for (i = 0; i < 18; i++) begin
        rst_event(3, 0, 0, 0);
        count_n(i);
        rst_event(m, 1 + (i % 3), (i % 2), i[3:0]);
        count_n(3);
        setv(4'd3);
        rst_event(m, 1, 1, 4'd8);
        count_n(5);
      end
    end
    // --- reset released while set is high / set_num nonzero
    step(0, 1, 4'd6); step(0, 1, 4'd6); step2(0, 1, 4'd6, 1, 1, 4'd6); step(1, 1, 4'd6); count_n(20);
    step(0, 1, 4'd6); step2(1, 1, 4'd6, 1, 0, 4'd6); count_n(20);
    step(0, 0, 4'd6); step2(0, 0, 4'd6, 1, 1, 4'd2); step(1, 0, 4'd6); count_n(20);

    // --- constrained random
    rand_phase(2500,  5,  5);
    rand_phase(2500, 30,  8);
    rand_phase(2500, 70, 10);
    rand_phase(2500, 95, 20);
    rand_phase(2500, 15,  1);
    rand_phase(2500, 50, 60);
    rand_phase(2500,  2,  0);
    rand_phase(1500, 100, 0);
    count_n(20);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
