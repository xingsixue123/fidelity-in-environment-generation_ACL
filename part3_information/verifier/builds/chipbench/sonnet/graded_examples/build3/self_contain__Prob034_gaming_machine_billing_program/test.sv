`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg        rst_n = 1'b1;
  reg [9:0]  money = 10'd0;
  reg        set = 1'b0, boost = 1'b0;
  wire [9:0] remain_ref, remain_dut;
  wire       yellow_ref, red_ref, yellow_dut, red_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                   .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                   .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

  reg [31:0] seed = 32'h5EED0034;
  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [11:0] r, input [11:0] d);
    integer i;
    begin
      if ((^r) !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 12; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({remain_ref, yellow_ref, red_ref}, {remain_dut, yellow_dut, red_dut})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b set=%b money=%0d boost=%b ref(rem,y,r)=%0d,%b,%b dut=%0d,%b,%b", $time,
                   rst_n, set, money, boost, remain_ref, yellow_ref, red_ref, remain_dut, yellow_dut, red_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  // One cycle.  The charged amount is limited so remain+money never exceeds 1023 (overflow behaviour unspecified).
  task automatic cyc(input r, input s, input [9:0] m, input b);
    reg [10:0] room;
    begin
      @(posedge clk); #2;
      room = 11'd1023 - remain_ref;
      if (s && m > room[9:0]) m = room[9:0];
      money = m; set = s; boost = b; rst_n = r;
    end
  endtask
  task automatic run(input integer n, input b);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(1, 0, $random(seed), b);   // money is don't-care while set=0
    end
  endtask
  task automatic charge(input [9:0] m, input b);
    cyc(1, 1, m, b);
  endtask
  task automatic glitch(input s, input [9:0] m, input b);
    begin
      @(posedge clk); #2;
      set = s; money = m; boost = b;
      rst_n = 1'b0;
      #4;
      rst_n = 1'b1;
    end
  endtask
  task automatic late_reset(input integer n, input s, input [9:0] m, input b);
    integer j;
    begin
      @(posedge clk); #6;
      rst_n = 1'b0;
      for (j = 0; j < n; j = j + 1) cyc(0, s, m, b);
      cyc(1, 0, 10'd0, b);
    end
  endtask
  task automatic reset_n(input integer n, input s, input [9:0] m, input b);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(0, s, m, b);
      cyc(1, 0, 10'd0, b);
    end
  endtask

  integer i, k, n;
  reg [31:0] r;
  initial begin
    #1 rst_n = 1'b0;
    cyc(0, 0, 0, 0); cyc(0, 1, 10'd50, 1);
    cyc(1, 0, 0, 0);
    run(4, 0); run(4, 1);                        // empty: red in both modes, nothing happens
    // normal mode: charge and count down through the yellow range to empty
    charge(10'd25, 0); run(30, 0);
    charge(10'd12, 0); run(14, 0);
    charge(10'd1, 0); run(4, 0);                 // 1 unit: yellow, then red/empty
    charge(10'd9, 0); run(12, 0);
    charge(10'd10, 0); run(12, 0);
    charge(10'd11, 0); run(13, 0);
    // boost mode: counts down by 2; odd balances hold at 1 (< cost)
    charge(10'd25, 1); run(15, 1);
    charge(10'd24, 1); run(15, 1);
    charge(10'd1, 1); run(4, 1);                 // 1 unit in boost: holds, red, yellow
    charge(10'd2, 1); run(4, 1);
    charge(10'd3, 1); run(4, 1);
    charge(10'd9, 1); run(8, 1);
    charge(10'd10, 1); run(8, 1);
    charge(10'd11, 1); run(8, 1);
    // 1 unit balance: boost gets stuck at 1 while normal mode drains it
    charge(10'd1, 0); cyc(1, 0, 0, 1); cyc(1, 0, 0, 1); cyc(1, 0, 0, 0); run(3, 0);
    charge(10'd1, 1); run(3, 1); cyc(1, 0, 0, 0); run(3, 0);
    charge(10'd2, 0); cyc(1, 0, 0, 1); run(4, 0);
    charge(10'd3, 0); cyc(1, 0, 0, 1); run(4, 0); run(2, 1);
    // boost toggling at every cycle over several balances
    for (n = 0; n < 40; n = n + 1) begin
      charge(n[9:0] + 10'd1, n[0]);
      for (k = 0; k < n + 3; k = k + 1) cyc(1, 0, 0, (k % 2) ? (n[1]) : ~n[1]);
    end
    // charging while playing, held charge, set in consecutive cycles, mode changes with set
    charge(10'd20, 0); charge(10'd5, 0); charge(10'd0, 0); run(3, 0);
    charge(10'd20, 1); charge(10'd5, 1); charge(10'd0, 1); run(3, 1);
    charge(10'd4, 0); run(2, 0); charge(10'd4, 0); run(2, 0); charge(10'd4, 1); run(2, 1); charge(10'd4, 1);
    for (i = 0; i < 30; i = i + 1) cyc(1, 1, i[9:0], i[0]);       // set every cycle
    run(10, 1); run(30, 0);
    // charge right when balance is zero / one / at the yellow thresholds
    for (i = 0; i < 13; i = i + 1) begin
      charge(i[9:0], 0); run(20, 0);
      charge(i[9:0], 1); run(10, 1);
    end
    for (i = 0; i < 14; i = i + 1) begin
      charge(10'd16, i[0]); run(i, i[0]); charge(10'd3, ~i[0]); run(6, i[0]);
    end
    // large values (stay within the 10-bit range)
    charge(10'd1000, 0); run(5, 0); charge(10'd18, 1); run(5, 1); charge(10'd0, 0); run(2, 0);
    charge(10'd1000, 1); run(10, 1); charge(10'd1023, 0); run(3, 0);        // limited to the room left
    charge(10'd1023, 1); run(3, 1);
    // drain from high balance: boost and normal in alternation until it is low again
    charge(10'd1023, 0); for (i = 0; i < 520; i = i + 1) cyc(1, 0, 0, i[0] | (i[3] & i[1]));
    // resets with different balances / modes / warning-flag states
    for (k = 0; k < 14; k = k + 1) begin
      charge(k[9:0] * 10'd2 + 10'd1, k[0]); run(k % 5, k[0]);
      case (k % 7)
        0: reset_n(1, 0, 0, 0);
        1: reset_n(2, 1, 10'd7, 1);
        2: glitch(0, 0, 0);
        3: late_reset(1, 0, 0, 1);
        4: glitch(1, 10'd33, 1);
        5: late_reset(2, 1, 10'd9, 0);
        6: begin cyc(0, 1, 10'd5, 1); cyc(1, 1, 10'd5, 1); cyc(0, 0, 0, 0); cyc(1, 0, 0, 0); end
      endcase
      run(5, 0); run(3, 1);
    end
    // reset when flags are in flight: right after charging from 0 (yellow about to rise), at the low boundary
    charge(10'd3, 0); reset_n(1, 0, 0, 0); run(4, 0);
    charge(10'd1, 1); cyc(1, 0, 0, 1); reset_n(1, 0, 0, 1); run(4, 1);
    charge(10'd20, 0); run(10, 0); reset_n(1, 1, 10'd8, 0); charge(10'd8, 0); run(10, 0);
    // random phase: resets rare, charging moderate
    for (k = 0; k < 6000; k = k + 1) begin
      r = $random(seed);
      case (r[8:0])
        9'd0:    cyc(0, r[9], r[19:10], r[20]);
        9'd1:    glitch(r[9], r[19:10], r[20]);
        9'd2:    late_reset(1 + r[10], r[9], r[19:10], r[20]);
        9'd3:    begin cyc(0, r[9], r[19:10], r[20]); cyc(0, r[10], r[19:10], r[21]); end
        default: begin
          if (r[31:28] < 4'd3) cyc(1, 1'b1, (r[27:24] < 4'd8) ? {6'd0, r[27:24]} : {2'd0, r[19:12]} , r[20]);
          else                  cyc(1, 1'b0, r[19:10], r[20] ^ r[21]);
        end
      endcase
      if (rst_n === 1'b0) cyc(1, 1'b0, r[19:10], r[22]);
    end
    // low-balance random phase (hits the thresholds a lot)
    for (k = 0; k < 4000; k = k + 1) begin
      r = $random(seed);
      if (r[3:0] == 4'd0) cyc(1, 1'b1, {7'd0, r[6:4]} , r[8]);
      else if (r[7:0] == 8'd1) cyc(0, r[8], r[19:10], r[20]);
      else cyc(1, 1'b0, r[19:10], r[8]);
      if (rst_n === 1'b0) cyc(1, 1'b0, 10'd0, r[22]);
    end
    run(20, 0);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #200_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
