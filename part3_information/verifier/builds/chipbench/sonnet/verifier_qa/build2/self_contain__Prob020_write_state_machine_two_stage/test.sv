`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;          // posedges at 5,15,..  negedges at 10,20,..

  reg  rst, data;
  wire flag_ref, flag_dut;

  RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
  TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

  // reference X/Z bits are wildcards, everything else must match exactly
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({255'b0, flag_ref}, {255'b0, flag_dut})) errors = errors + 1;
      #5;
    end
  end

  // One clock cycle of stimulus, entered right after a posedge (P).
  // data takes the value nd at P+2.  Reset may be asserted (a_slot) and/or
  // released (r_slot) at one of four times inside the cycle:
  // slot 0 = P+1, 1 = P+3, 2 = P+6, 3 = P+8 (-1 = none).
  reg nd;
  task step(input integer a_slot, input integer r_slot);
    begin
      #1; if (a_slot == 0) rst = 1'b0; if (r_slot == 0) rst = 1'b1;
      #1; data = nd;
      #1; if (a_slot == 1) rst = 1'b0; if (r_slot == 1) rst = 1'b1;
      #3; if (a_slot == 2) rst = 1'b0; if (r_slot == 2) rst = 1'b1;
      #2; if (a_slot == 3) rst = 1'b0; if (r_slot == 3) rst = 1'b1;
      @(posedge clk);
    end
  endtask

  // data generator: mode 0..6 (densities, runs of ones, all ones, all zeros)
  integer mode, run_left;
  reg     run_val;
  task pick;
    begin
      case (mode)
        0: nd = $urandom;
        1: nd = (($urandom % 8) != 0);
        2: nd = (($urandom % 8) == 0);
        3: begin                                   // runs: ones 1..9, zeros 1..4
             if (run_left == 0) begin
               run_val = ~run_val;
               run_left = run_val ? 1 + ($urandom % 9) : 1 + ($urandom % 4);
             end
             nd = run_val; run_left = run_left - 1;
           end
        4: nd = 1'b1;
        5: nd = (($urandom % 4) != 0);
        default: nd = (($urandom % 16) == 0);
      endcase
    end
  endtask

  integer a_s, r_s, hold;
  // n cycles with random data; with p>0 a reset event starts with probability 1/p per cycle
  task run(input integer n, input integer p);
    integer k;
    begin
      for (k = 0; k < n; k = k + 1) begin
        if ((k % 37) == 0) mode = $urandom % 7;
        pick;
        a_s = -1; r_s = -1;
        if (rst === 1'b1) begin
          if (p > 0 && ($urandom % p) == 0) begin
            a_s = $urandom % 4;
            if (a_s < 3 && ($urandom % 3) == 0) r_s = a_s + 1 + ($urandom % (3 - a_s));
            else hold = $urandom % 4;
          end
        end else begin
          if (hold == 0) r_s = $urandom % 4; else hold = hold - 1;
        end
        step(a_s, r_s);
      end
    end
  endtask

  task dstep(input v);     // directed data bit, no reset event
    begin nd = v; step(-1, -1); end
  endtask

  integer q, w;
  initial begin
    rst <= 1'b0; data <= 1'b0;     // reset from t=0
    nd = 1'b0; mode = 0; run_left = 0; run_val = 1'b0; hold = 1;
    @(posedge clk);                // t=5, still in reset
    // data=1 held during reset: must not move the state
    nd = 1'b1; step(-1, -1); step(-1, -1);
    nd = 1'b1; step(-1, 0);        // release at P+1
    // directed: four ones reach S4, then various continuations
    dstep(1); dstep(1); dstep(1); dstep(1); dstep(0); dstep(0);
    dstep(1); dstep(1); dstep(1); dstep(1); dstep(1); dstep(1); dstep(1); dstep(1); dstep(1); dstep(0);
    dstep(1); dstep(0); dstep(1); dstep(0); dstep(1); dstep(0); dstep(1); dstep(1); dstep(1); dstep(0); dstep(0); dstep(0);
    // reset while in S4 (flag=1) at every slot, data 0 / 1 around it
    for (q = 0; q < 16; q = q + 1) begin
      dstep(1); dstep(1); dstep(1); dstep(1);        // now in S4
      nd = q[2]; step(q % 4, -1);                    // assert reset somewhere in the S4 cycle
      hold = q % 3;
      nd = q[3]; run(hold + 2, 0);
      dstep(1); dstep(1); dstep(1); dstep(0); dstep(1);
    end
    run(500, 0);
    run(1500, 10);
    run(1500, 4);
    run(600, 25);
    run(100, 0);
    while (rst !== 1'b1) run(1, 0);
    run(30, 0);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
