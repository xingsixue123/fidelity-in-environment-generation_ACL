`timescale 1ns/1ps
`default_nettype wire
module tb;
  // clock: period 10 ns, posedge at t = 5, 15, 25, ...
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst_n;
  wire [3:0] g_ref, g_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .gray_out(g_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .gray_out(g_dut));

  function automatic bit mism(input [3:0] r, input [3:0] d);
    mism = 0;
    for (int i = 0; i < 4; i++)
      if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism(g_ref, g_dut)) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b gray_out ref=%b dut=%b", $time, rst_n, g_ref, g_dut);
      end
    end
  endtask
  // sample 6x per cycle, away from edges / input changes: posedge+1,+3,+4,+6,+8,+9
  always @(posedge clk) begin
    #1 compare; #2 compare; #1 compare; #2 compare; #2 compare; #1 compare;
  end

  // one cycle: rst_n = r1 at posedge+2, rst_n = r2 at posedge+7
  task automatic step2(input r1, input r2);
    begin
      @(posedge clk); #2;
      rst_n = r1;
      #5;
      rst_n = r2;
    end
  endtask
  task automatic step(input r);
    step2(r, r);
  endtask

  // reset events (inputs change only at posedge+2 / posedge+7, never on an edge)
  //  kind 0: low from +7, stays low over exactly one clock edge, released at +7 of the next cycle
  //  kind 1: glitch low +2 .. +7 inside one cycle (no clock edge inside; only an async reset can react)
  //  kind 2: low from +7 until +2 of the next cycle (one clock edge inside)
  //  kind 3: low from +2 for n+1 clock edges
  //  kind 4: low from +7, then n further low cycles
  task automatic rst_event(input integer kind, input integer n);
    begin
      case (kind)
        0: begin step2(1, 0); step2(0, 1); end            // low from +7 over one edge, released at +7 next cycle (edge seen low)
        1: step2(0, 1);                                   // glitch, no edge inside
        2: begin step2(1, 0); step2(1, 1); end            // low from +7 until +2 of next cycle (one edge inside)
        3: begin step(0); repeat (n) step(0); end         // low for n+1 edges
        default: begin step2(1, 0); repeat (n) step(0); end
      endcase
    end
  endtask

  integer k, t, i, nn;
  initial begin
    rst_n = 0;
    step(0); step(0); step(0);
    chk_en = 1;
    step(0);

    // --- long clean runs: first 0001 at 2nd edge, 16 values, wrap-around, several periods (32 edges each)
    repeat (200) step(1);
    rst_event(3, 2);
    repeat (140) step(1);

    // --- reset after k edges (every parity, every phase of the sequence), of every kind
    for (k = 0; k < 70; k++) begin
      for (t = 0; t < 5; t++) begin
        rst_event(3, t % 2);               // start from reset, 1 or 2 cycles
        repeat (k) step(1);
        rst_event(t, 1 + (k % 3));         // interrupt
        repeat (5 + (k % 4)) step(1);
      end
    end

    // --- constrained random: p = chance of a reset event per cycle (percent)
    for (i = 0; i < 10; i++) begin
      nn = (i < 3) ? 2 : (i < 6) ? 6 : (i < 8) ? 20 : 45;
      repeat (1500) begin
        if (($urandom % 100) < nn) rst_event($urandom % 5, $urandom % 4);
        else step(1);
      end
      repeat (80) step(1);
    end
    repeat (80) step(1);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
