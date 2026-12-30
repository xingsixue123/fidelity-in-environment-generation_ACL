`timescale 1ns/1ps
`default_nettype wire
module tb;
  // clock: period 10 ns, posedge at t = 5, 15, 25, ...
  reg clk = 0;
  always #5 clk = ~clk;

  reg  rst, data;
  wire flag_ref, flag_dut;

  RefModule u_ref (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
  TopModule u_dut (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (flag_ref !== 1'bx && flag_ref !== 1'bz && flag_ref !== flag_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst=%b data=%b flag ref=%b dut=%b", $time, rst, data, flag_ref, flag_dut);
      end
    end
  endtask
  // sample 6x per cycle, never on an edge or on an input change: posedge+1,+3,+4,+6,+8,+9
  always @(posedge clk) begin
    #1 compare; #2 compare; #1 compare; #2 compare; #2 compare; #1 compare;
  end

  // one cycle: (rst,data) applied at posedge+2, (rst,data) applied again at posedge+7
  task automatic step2(input r1, input d1, input r2, input d2);
    begin
      @(posedge clk); #2;
      rst = r1; data = d1;
      #5;
      rst = r2; data = d2;
    end
  endtask
  task automatic step(input r, input d);
    step2(r, d, r, d);
  endtask

  // random phase: p_rst/p_data are in percent
  task automatic rand_phase(input integer n, input integer p_data1, input integer p_rstev, input integer p_mid);
    integer k, ev;
    reg r1, r2, d1, d2;
    begin
      for (k = 0; k < n; k++) begin
        r1 = 1; r2 = 1;
        d1 = (($urandom % 100) < p_data1);
        d2 = ($urandom % 4 == 0) ? (($urandom % 100) < p_data1) : d1;   // sometimes data changes again at posedge+7
        if (($urandom % 100) < p_rstev) begin
          ev = $urandom % 6;
          case (ev)
            0: begin r1 = 0; r2 = 0; end                    // low across a clock edge, stays low
            1: begin r1 = 0; r2 = 1; end                    // low pulse between edges (no clock edge inside)
            2: begin r1 = 1; r2 = 0; end                    // goes low late in the cycle (asynchronous!)
            3: begin r1 = 0; r2 = 0; end
            4: begin r1 = 1; r2 = 0; end
            default: begin r1 = 0; r2 = 1; end
          endcase
        end else if (($urandom % 100) < p_mid) begin
          r1 = 1; r2 = 1;
        end
        step2(r1, d1, r2, d2);
        // sometimes keep reset low for several more cycles
        if (r2 == 0 && ($urandom % 3 == 0)) begin
          repeat ($urandom % 4) step(0, $urandom);
        end
      end
    end
  endtask

  integer i, j, s;
  initial begin
    rst = 0; data = 0;
    step(0, 0); step(0, 1); step(0, 0);
    chk_en = 1;
    step(0, 1);

    // --- directed: all-ones walk through every state, wrapping S4->S1
    step(1, 0);
    for (i = 0; i < 14; i++) step(1, 1);
    // --- hold in every state with data=0, then move on
    for (s = 0; s < 5; s++) begin
      step(0, 0); step(0, 0);
      repeat (s) step(1, 1);
      repeat (4) step(1, 0);
      repeat (2) step(1, 1);
      repeat (3) step(1, 0);
      step(1, 1); step(1, 0);
    end
    // --- every 8-bit data sequence applied from reset (hits every state/data transition, every length of dwell)
    for (i = 0; i < 256; i++) begin
      step(0, i[0]);
      for (j = 0; j < 8; j++) step(1, i[j]);
      step(1, 0); step(1, 0);
    end
    // --- asynchronous reset while in S4, S1..S3: flag must fall at once; also pulses that never see a clock edge
    for (s = 1; s <= 4; s++) begin
      step(0, 0);
      repeat (s) step(1, 1);          // now in state S<s> (S4 for s=4)
      step2(1, 1, 0, 1);              // reset goes low at posedge+7 (state was S<s>)
      step2(0, 1, 1, 1);              // still low, rises at +7
      repeat (5) step(1, 1);
      repeat (s) step(1, 1);
      step2(0, 1, 1, 0);              // low pulse inside one cycle, no clock edge in it
      repeat (6) step(1, 1);
      step2(0, 1, 1, 1);
      step2(1, 1, 0, 0);
      step2(1, 0, 1, 1);              // pulse low from +7 to the next +2 (spans a clock edge)
      repeat (6) step(1, 1);
    end
    // --- reset low at several different moments around the S4 entry
    for (s = 0; s < 6; s++) begin
      step(0, 0);
      repeat (3) step(1, 1);
      step2(1, 1, 1, 1);              // enters S4 at the next edge
      step2(1, 1, (s % 2) == 0, 1);
      step2((s % 3) != 0, 1, 0, 0);
      step2(1, 1, 1, 1);
      repeat (3) step(1, 1);
    end

    // --- constrained random
    rand_phase(1500, 85, 4, 0);
    rand_phase(1500, 60, 3, 0);
    rand_phase(1500, 30, 3, 0);
    rand_phase(1500, 92, 10, 0);
    rand_phase(1500, 50, 25, 0);
    rand_phase(1500, 75, 1, 0);
    rand_phase(1500, 100, 2, 0);
    rand_phase(1000, 15, 2, 0);

    step(1, 1);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
