`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;          // posedges at 5,15,..  negedges at 10,20,..

  reg  rst, d1, d2, sel;
  wire o1_r, o2_r, o3_r, o1_d, o2_d, o3_d;

  RefModule ref_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1_r), .out2(o2_r), .out3(o3_r));
  TopModule dut_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1_d), .out2(o2_d), .out3(o3_d));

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
      if (!eqx({253'b0, o1_r, o2_r, o3_r}, {253'b0, o1_d, o2_d, o3_d})) errors = errors + 1;
      #5;
    end
  end

  // One clock cycle of stimulus, entered right after a posedge (P).
  // d1/d2/sel take the values nd1/nd2/nsel at P+2.  Reset may be asserted
  // (a_slot) and/or released (r_slot) at one of four times inside the cycle:
  // slot 0 = P+1, 1 = P+3, 2 = P+6, 3 = P+8 (-1 = none).
  reg nd1, nd2, nsel;
  task step(input integer a_slot, input integer r_slot);
    begin
      #1; if (a_slot == 0) rst = 1'b0; if (r_slot == 0) rst = 1'b1;
      #1; d1 = nd1; d2 = nd2; sel = nsel;
      #1; if (a_slot == 1) rst = 1'b0; if (r_slot == 1) rst = 1'b1;
      #3; if (a_slot == 2) rst = 1'b0; if (r_slot == 2) rst = 1'b1;
      #2; if (a_slot == 3) rst = 1'b0; if (r_slot == 3) rst = 1'b1;
      @(posedge clk);
    end
  endtask

  task dstep(input a, input b, input s);    // directed cycle, no reset event
    begin nd1 = a; nd2 = b; nsel = s; step(-1, -1); end
  endtask

  // random mode: coin densities (in 1/8) and probability of toggling sel (in 1/8)
  integer pd1, pd2, ptog, mode;
  task setmode(input integer m);
    begin
      case (m)
        0: begin pd1 = 4; pd2 = 4; ptog = 0; end
        1: begin pd1 = 2; pd2 = 1; ptog = 1; end
        2: begin pd1 = 1; pd2 = 1; ptog = 4; end
        3: begin pd1 = 8; pd2 = 8; ptog = 2; end     // both coins together, d1 counts
        4: begin pd1 = 0; pd2 = 6; ptog = 1; end
        5: begin pd1 = 6; pd2 = 0; ptog = 0; end
        6: begin pd1 = 4; pd2 = 4; ptog = 8; end     // sel random every cycle
        7: begin pd1 = 1; pd2 = 0; ptog = 1; end     // slow accumulation
        default: begin pd1 = 3; pd2 = 3; ptog = 3; end
      endcase
    end
  endtask

  integer a_s, r_s, hold;
  // n cycles of random traffic; with p>0 a reset event starts with probability 1/p per cycle
  task run(input integer n, input integer p);
    integer k;
    begin
      for (k = 0; k < n; k = k + 1) begin
        if ((k % 29) == 0) begin mode = $urandom % 9; setmode(mode); end
        nd1 = (($urandom % 8) < pd1);
        nd2 = (($urandom % 8) < pd2);
        if (($urandom % 8) < ptog) nsel = ~nsel;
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

  integer q;
  initial begin
    rst <= 1'b0; d1 <= 1'b0; d2 <= 1'b0; sel <= 1'b0;     // reset from t=0
    nd1 = 0; nd2 = 0; nsel = 0; hold = 1; pd1 = 4; pd2 = 4; ptog = 2;
    @(posedge clk);                // t=5, still in reset
    // coins while in reset are not counted
    dstep(1,0,0); dstep(0,1,0); dstep(1,1,1); dstep(1,0,1);
    nd1 = 1; nd2 = 0; nsel = 0; step(-1, 1);       // release at P+3, d1 high around the first counting edge
    // ---- directed, beverage 1 (3 units) ----
    dstep(1,0,0); dstep(1,0,0); dstep(1,0,0);      // amount 3 -> out1
    dstep(1,1,0);                                  // dispense cycle, coins ignored
    dstep(0,0,0); dstep(0,0,0);                    // amount must be 0
    dstep(0,1,0); dstep(0,1,0);                    // amount 4 -> out1 + out3
    dstep(0,1,0);                                  // dispense, coin ignored
    dstep(1,0,0); dstep(0,1,0);                    // amount 3 -> out1 only
    dstep(0,0,0);
    dstep(0,1,0); dstep(1,1,0); dstep(0,0,0);      // amount 3 via d2 + d1(both), then dispense
    dstep(0,0,0); dstep(0,0,0);
    // ---- directed, beverage 2 (5 units) ----
    dstep(0,1,1); dstep(0,1,1); dstep(1,0,1);      // amount 5 -> out2, no change
    dstep(1,1,1);                                  // dispense, coins ignored
    dstep(0,0,1);
    dstep(0,1,1); dstep(0,1,1); dstep(0,1,1);      // amount 6 -> out2 + out3
    dstep(0,1,1);
    dstep(0,0,1); dstep(0,0,1);
    dstep(1,1,1); dstep(1,1,1); dstep(1,1,1); dstep(1,1,1); dstep(1,1,1);   // five x d1: amount 5
    dstep(0,0,1); dstep(0,0,1);
    // ---- sel toggling in the middle of accumulation ----
    dstep(0,1,1); dstep(0,1,1);                    // amount 4 with sel=1: nothing
    dstep(0,0,1); dstep(0,0,0);                    // sel -> 0 : out1 + out3, dispense
    dstep(0,0,0);
    dstep(0,1,0); dstep(0,0,1); dstep(0,0,0);      // amount 2, toggle, 2 -> still nothing
    dstep(1,0,1); dstep(1,0,0);                    // amount 3: sel=0 -> out1, dispense
    dstep(0,0,0);
    dstep(0,1,1); dstep(0,1,1); dstep(0,1,1);      // amount 6, sel=1 -> out2+out3
    dstep(0,0,0);                                  // sel flips to 0 in dispense cycle? (cycle after has amount 0)
    dstep(0,1,1); dstep(0,1,1); dstep(0,0,0); dstep(0,0,1); dstep(0,0,0);   // amount 4: out1+out3 with sel=0 only
    dstep(0,0,0); dstep(0,0,0);
    // ---- reset between edges while amount > 0 and while outputs are high ----
    for (q = 0; q < 24; q = q + 1) begin
      nsel = q[0];
      dstep(0,1,q[0]); dstep(0,1,q[0]); dstep(1,0,q[0]); dstep(1,0,q[0]); dstep(0,0,q[0]);
      nd1 = 1; nd2 = 1; nsel = q[0]; step(q % 4, -1);
      hold = q % 3;
      nd1 = 1; nd2 = q[1]; nsel = q[2]; run(hold + 3, 0);
      dstep(1,0,q[1]); dstep(0,0,q[1]);
    end
    run(2500, 0);
    run(3500, 9);
    run(3000, 3);
    run(1500, 25);
    run(100, 0);
    while (rst !== 1'b1) run(1, 0);
    run(30, 0);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
