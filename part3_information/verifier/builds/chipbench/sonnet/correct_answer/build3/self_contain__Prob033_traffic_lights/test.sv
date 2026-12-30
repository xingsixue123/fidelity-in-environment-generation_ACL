`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n, pass_request;
  wire [7:0] r_clock, d_clock;
  wire r_red, r_yellow, r_green, d_red, d_yellow, d_green;

  RefModule rm  (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(r_clock),
                 .red(r_red), .yellow(r_yellow), .green(r_green));
  TopModule dut (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(d_clock),
                 .red(d_red), .yellow(d_yellow), .green(d_green));

  integer errors = 0, samples = 0;
  reg chk_en = 1'b0;

  task automatic check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if ({r_clock, r_red, r_yellow, r_green} !== {d_clock, d_red, d_yellow, d_green}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t pass=%b rst_n=%b ref clock=%0d rYG=%b%b%b dut clock=%0d rYG=%b%b%b", $time, pass_request, rst_n,
                     r_clock, r_red, r_yellow, r_green, d_clock, d_red, d_yellow, d_green);
        end
      end
    end
  endtask

  always @(posedge clk) begin #4.5 check(); #5 check(); end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #30000000; $display("TIMEOUT"); $finish; end

  // ---- helpers: everything starts/ends at posedge+1 ----
  task automatic run(input integer n);
    begin repeat (n) @(posedge clk); #1; end
  endtask

  // asynchronous reset: assert at posedge+a, low for 'hold' edges (0 = glitch with no edge inside), release
  // 'rel' ns after the last held edge, then pass nothing (caller continues at posedge+1 after the next edge)
  task automatic do_reset(input integer a, input integer hold, input integer rel);
    begin
      #(a-1) rst_n = 1'b0;
      if (hold == 0) begin
        #((a + rel > 9) ? (9 - a) : rel) rst_n = 1'b1;
        @(posedge clk); #1;
      end else begin
        repeat (hold) @(posedge clk);
        #(rel) rst_n = 1'b1;
        @(posedge clk); #1;
      end
    end
  endtask
  // same, but the edge after the release is left to the caller (returns at posedge+1+... of the last reset edge region)
  // pass_request = 1 for exactly one edge, n edges from now
  task automatic pass_at(input integer n);   // n edges of pass=0, then one edge with pass=1, then pass=0 again
    begin
      pass_request = 1'b0; run(n);
      pass_request = 1'b1; run(1);
      pass_request = 1'b0;
    end
  endtask

  // random pass_request with probability p/256 per edge for n edges
  task automatic rnd_pass(input integer n, input integer p);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        pass_request = ($urandom_range(0, 255) < p);
        run(1);
      end
      pass_request = 1'b0;
    end
  endtask

  // pass_request follows the reference's counter: pulses (one edge) when the reference shows a given clock value in green
  task automatic pass_when_clock(input integer val, input integer n_edges);
    integer i;
    begin
      for (i = 0; i < n_edges; i = i + 1) begin
        pass_request = (r_green && (r_clock == val));
        run(1);
      end
      pass_request = 1'b0;
    end
  endtask

  integer k, j, p, hold, v, dens;
  initial begin
    rst_n = 1'b1; pass_request = 1'b0;
    #2 rst_n = 1'b0;
    chk_en = 1'b1;
    #35;
    rst_n = 1'b1;
    @(posedge clk); #1;

    // ---- 1: five full light cycles without any request (red 10, green 60, yellow 5 + start-up)
    run(3 + 5 * 75 + 7);
    // ---- 2: single-edge request at every position of the first 2 light cycles (start-up, red, green, yellow, red, green...)
    for (p = 0; p < 160; p = p + 1) begin
      do_reset(3 + (p % 6), 1 + (p % 3), 1 + (p % 8));
      pass_at(p);
      run(100);
    end
    // ---- 3: request held high from position p until the end of a 100-edge window
    for (p = 0; p < 90; p = p + 1) begin
      do_reset(2 + (p % 7), 1 + (p % 2), 1 + (p % 8));
      pass_request = 1'b0; run(p);
      pass_request = 1'b1; run(100);
      pass_request = 1'b0; run(3);
    end
    // ---- 4: request exactly when the green counter shows each value 60..1 (via the reference's output)
    for (v = 60; v >= 1; v = v - 1) begin
      do_reset(4, 1, 5);
      pass_when_clock(v, 3 + 10 + 60 + 5 + 12);
      run(80);
    end
    // 4b: request while the counter shows v for two consecutive edges and for each value, plus held through green
    for (v = 60; v >= 8; v = v - 3) begin
      do_reset(6, 2, 2);
      pass_request = 1'b0;
      k = 0;
      while (!(r_green && (r_clock == v)) && k < 100) begin run(1); k = k + 1; end
      pass_request = 1'b1; run(2);
      pass_request = 1'b0; run(70);
    end
    // ---- 5: two requests in the same green phase (second one must not shorten again / must not extend)
    for (k = 0; k < 40; k = k + 1) begin
      do_reset(5, 1, 3);
      run(13 + (k % 8));
      pass_at(k);
      pass_at((k * 7) % 25);
      run(150);
    end
    // ---- 6: reset at every position of two light cycles, with request pending/idle (nothing may survive a reset)
    for (p = 0; p < 170; p = p + 1) begin
      pass_request = (p % 5) == 0;
      run(p);
      do_reset(2 + (p % 7), 1 + (p % 3), 1 + (p % 8));
      pass_request = 1'b0;
      run(3 + (p % 11));
    end
    // ---- 6b: reset glitches (no edge inside) at every position of the first 90 edges
    for (p = 0; p < 90; p = p + 1) begin
      run(p);
      do_reset(2 + (p % 6), 0, 1 + (p % 3));
      run(5 + (p % 4));
    end
    // ---- 6c: reset held over many edges while pass_request toggles
    for (k = 0; k < 20; k = k + 1) begin
      run(20 + 7 * k);
      #1 rst_n = 1'b0;
      for (j = 0; j < 6; j = j + 1) begin pass_request = j[0]; run(1); end
      #(k % 7) rst_n = 1'b1;
      pass_request = (k % 2);
      run(1);
      pass_request = 1'b0;
      run(30);
    end
    // ---- 7: long runs with various request densities (p/256 per edge)
    for (dens = 0; dens <= 256; dens = dens + 1) begin
      case (dens)
        0, 1, 3, 6, 12, 25, 50, 100, 200, 256: begin
          do_reset(3, 1, 4);
          rnd_pass(1200, dens);
          run(5);
        end
        default: ;
      endcase
    end
    // ---- 8: random resets during random activity
    for (j = 0; j < 300; j = j + 1) begin
      rnd_pass($urandom_range(1, 140), $urandom_range(0, 256));
      hold = $urandom_range(0, 3);
      do_reset($urandom_range(2, 8), hold, (hold == 0) ? 1 : $urandom_range(1, 8));
    end
    rnd_pass(3000, 20);
    run(10);
    $finish;
  end
endmodule
