`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n, set;
  reg [3:0] set_num;
  wire [3:0] r_num, d_num;
  wire r_zero, d_zero;

  RefModule rm  (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(r_zero), .number(r_num));
  TopModule dut (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(d_zero), .number(d_num));

  integer errors = 0, samples = 0;
  reg chk_en = 1'b0;

  task automatic check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if ({r_num, r_zero} !== {d_num, d_zero}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t set=%b set_num=%h ref num=%h zero=%b dut num=%h zero=%b", $time, set, set_num, r_num, r_zero, d_num, d_zero);
        end
      end
    end
  endtask

  always @(posedge clk) begin #4.5 check(); #5 check(); end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #6000000; $display("TIMEOUT"); $finish; end

  // all tasks start and end at posedge+1
  task automatic run(input integer n);
    begin repeat (n) @(posedge clk); #1; end
  endtask

  task automatic do_reset(input integer a, input integer hold, input integer rel);
    begin
      #(a-1) rst_n = 1'b0;
      if (hold == 0) begin
        #((a + rel > 9) ? (9 - a) : rel) rst_n = 1'b1;   // glitch: no clock edge inside the low pulse
      end else begin
        repeat (hold) @(posedge clk);
        #(rel) rst_n = 1'b1;
      end
      @(posedge clk); #1;
    end
  endtask

  // random set / set_num: set with probability ps/32 per cycle, set_num random (biased to 0/F by 'ext')
  task automatic rnd(input integer n, input integer ps, input integer ext);
    integer i, r;
    begin
      for (i = 0; i < n; i = i + 1) begin
        set = ($urandom_range(0, 31) < ps);
        r = $urandom_range(0, 15);
        if (ext != 0 && $urandom_range(0, 3) == 0) r = ($urandom_range(0, 1)) ? 0 : 15;
        set_num = r[3:0];
        run(1);
      end
    end
  endtask

  integer k, j, v, w;
  initial begin
    rst_n = 1'b1; set = 1'b0; set_num = 4'd0;
    #2 rst_n = 1'b0;
    chk_en = 1'b1;
    #35;
    rst_n = 1'b1;
    @(posedge clk); #1;
    // free running (several wraps)
    set = 0; set_num = 4'h5; run(70);
    // single set to every value, then watch the next 20 cycles (checks the one-cycle lag and the zero flag)
    for (v = 0; v < 16; v = v + 1) begin
      set = 1; set_num = v[3:0]; run(1);
      set = 0; set_num = ~v[3:0]; run(20);
    end
    // set held over several cycles with changing set_num
    for (k = 1; k <= 6; k = k + 1) begin
      set = 1;
      for (j = 0; j < 12; j = j + 1) begin set_num = (j * k + 3) & 15; run(1); end
      set = 0; run(8);
    end
    // set with the same value as the free-running count would give / set_num=0 repeatedly
    set = 1; set_num = 0; run(6); set = 0; run(5);
    set = 1; set_num = 4'hF; run(6); set = 0; run(20);
    // reset at every counter phase; first edges after reset with set low / high
    for (k = 0; k < 40; k = k + 1) begin
      set = k[0]; set_num = k[4:1];
      do_reset(2 + (k % 7), 1 + (k % 3), 1 + (k % 8));
      set = k[2]; set_num = (k * 5) & 15;
      run(1);
      set = 0; run(k % 20);
    end
    for (k = 0; k < 30; k = k + 1) begin
      set = 0;
      run(k % 19);
      set = (k % 3) == 0; set_num = k[3:0];
      do_reset(2 + (k % 5), 0, 1 + (k % 3));
      set = (k % 4) == 0; set_num = ~k[3:0];
      run(1);
      set = 0; run(k % 11);
    end
    // reset asserted while set is high / held
    set = 1; set_num = 4'h9; do_reset(3, 3, 2); run(4); set = 0; run(20);
    set = 1; set_num = 4'h0; do_reset(8, 2, 1); run(1); set = 0; run(20);
    // random with different set densities
    for (j = 0; j <= 32; j = j + 4) begin
      rnd(200, j, 0);
      rnd(200, j, 1);
    end
    rnd(300, 1, 0);
    rnd(300, 2, 1);
    // random with random resets
    for (j = 0; j < 400; j = j + 1) begin
      rnd($urandom_range(1, 40), $urandom_range(0, 32), $urandom_range(0, 1));
      case ($urandom_range(0, 3))
        0: do_reset($urandom_range(2, 8), 0, 1);
        1: do_reset($urandom_range(2, 7), 1, $urandom_range(1, 8));
        2: do_reset($urandom_range(2, 8), 2, $urandom_range(1, 8));
        3: do_reset($urandom_range(2, 8), $urandom_range(3, 5), $urandom_range(1, 8));
      endcase
    end
    rnd(500, 3, 1);
    $finish;
  end
endmodule
