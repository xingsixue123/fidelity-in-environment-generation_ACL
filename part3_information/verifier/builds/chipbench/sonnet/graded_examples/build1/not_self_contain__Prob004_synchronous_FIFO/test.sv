`timescale 1ns/1ps
`default_nettype wire

// The dual-port RAM that the prompt says is "provided" (candidates must not define it): exact copy of the prompt text.
module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
    if(wenc)
        RAM_MEM[waddr] <= wdata;
end

always @(posedge rclk) begin
    if(renc)
        rdata <= RAM_MEM[raddr];
end

endmodule

module tb;
  // ---- clock: period 10 ns, posedge at t=5,15,25,... ----
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst_n, winc, rinc;
  reg  [7:0] wdata;

  // configuration 1: default parameters (WIDTH=8, DEPTH=16)
  wire       wfull_ref, rempty_ref, wfull_dut, rempty_dut;
  wire [7:0] rdata_ref, rdata_dut;
  RefModule u_ref (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

  // configuration 2: WIDTH=5, DEPTH=8 (checks that the design really is parameterised)
  wire       wfull_ref2, rempty_ref2, wfull_dut2, rempty_dut2;
  wire [4:0] rdata_ref2, rdata_dut2;
  RefModule #(.WIDTH(5), .DEPTH(8)) u_ref2 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata[4:0]), .wfull(wfull_ref2), .rempty(rempty_ref2), .rdata(rdata_ref2));
  TopModule #(.WIDTH(5), .DEPTH(8)) u_dut2 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata[4:0]), .wfull(wfull_dut2), .rempty(rempty_dut2), .rdata(rdata_dut2));

  // ref bits that are X/Z are don't-care; X/Z in the DUT where the ref is known is a mismatch
  function automatic bit mism(input [7:0] r, input [7:0] d);
    begin
      mism = 0;
      if ((^r) !== 1'bx) mism = (r !== d);                  // fast path: ref fully known
      else
        for (int i = 0; i < 8; i++)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  reg blank = 0;                        // reset style (sync/async) is not specified: nothing is compared from a rst_n change until the next posedge+1
  always @(rst_n) blank = 1;
  always @(posedge clk) begin #0.5 blank = 0; end

  task automatic compare;
    if (chk_en && !blank) begin
      samples++;
      if (mism({7'b0, wfull_ref}, {7'b0, wfull_dut}) || mism({7'b0, rempty_ref}, {7'b0, rempty_dut}) || mism(rdata_ref, rdata_dut) ||
          mism({7'b0, wfull_ref2}, {7'b0, wfull_dut2}) || mism({7'b0, rempty_ref2}, {7'b0, rempty_dut2}) || mism({3'b0, rdata_ref2}, {3'b0, rdata_dut2})) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b winc=%b rinc=%b | cfg1 full ref=%b dut=%b empty ref=%b dut=%b rdata ref=%h dut=%h | cfg2 full ref=%b dut=%b empty ref=%b dut=%b rdata ref=%h dut=%h",
                   $time, rst_n, winc, rinc, wfull_ref, wfull_dut, rempty_ref, rempty_dut, rdata_ref, rdata_dut, wfull_ref2, wfull_dut2, rempty_ref2, rempty_dut2, rdata_ref2, rdata_dut2);
      end
    end
  endtask
  // sample 4x per cycle, away from the clock edges / input changes: posedge+1, +3, negedge+1 (+6), +9
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // coverage counters (information only)
  integer cov_full = 0, cov_empty = 0, cov_wblk = 0, cov_rblk = 0, cov_both = 0, cov_wrap = 0;
  always @(posedge clk) if (chk_en && rst_n) begin
    if (wfull_ref === 1'b1) cov_full++;
    if (rempty_ref === 1'b1) cov_empty++;
    if (winc && wfull_ref === 1'b1) cov_wblk++;
    if (rinc && rempty_ref === 1'b1) cov_rblk++;
    if (winc && rinc && wfull_ref === 1'b0 && rempty_ref === 1'b0) cov_both++;
  end

  // ---------------- stimulus: inputs change 2 ns after a rising edge ----------------
  task automatic step(input r_n, input w, input r, input [7:0] d);
    begin
      @(posedge clk); #2;
      rst_n = r_n; winc = w; rinc = r; wdata = d;
    end
  endtask
  task automatic idle(input integer n);
    repeat (n) step(1, 0, 0, $urandom);
  endtask
  task automatic do_reset(input integer n, input integer noisy);
    repeat (n) step(0, noisy ? ($urandom % 2) : 0, noisy ? ($urandom % 2) : 0, $urandom);
  endtask
  task automatic write_n(input integer n);              // n consecutive write attempts, no reads
    repeat (n) step(1, 1, 0, $urandom);
  endtask
  task automatic read_n(input integer n);               // n consecutive read attempts, no writes
    repeat (n) step(1, 0, 1, $urandom);
  endtask
  task automatic both_n(input integer n);
    repeat (n) step(1, 1, 1, $urandom);
  endtask
  task automatic rand_n(input integer n, input integer pw, input integer pr);   // pw/pr in percent
    repeat (n) step(1, ($urandom % 100) < pw, ($urandom % 100) < pr, $urandom);
  endtask

  integer pwt [0:11];
  integer prt [0:11];
  integer seg, lvl, k;

  initial begin
    pwt[0]=100; prt[0]=0;   pwt[1]=0;   prt[1]=100; pwt[2]=50;  prt[2]=50;  pwt[3]=80;  prt[3]=30;
    pwt[4]=30;  prt[4]=80;  pwt[5]=100; prt[5]=100; pwt[6]=90;  prt[6]=90;  pwt[7]=10;  prt[7]=10;
    pwt[8]=60;  prt[8]=40;  pwt[9]=40;  prt[9]=60;  pwt[10]=95; prt[10]=70; pwt[11]=70; prt[11]=95;

    rst_n = 1; winc = 0; rinc = 0; wdata = 8'h5A;
    #7 rst_n = 0;                                   // first reset (a real falling edge for async designs, spans edges 15/25/35 for sync ones)
    repeat (3) step(0, $urandom % 2, $urandom % 2, $urandom);
    chk_en = 1;                                     // outputs must now be in the reset state: not full, empty
    do_reset(2, 1);
    idle(3);

    // ---- basic behaviour ----
    read_n(3);                                      // read on empty: nothing happens
    idle(2);
    step(1, 1, 0, 8'hA1); idle(3);                  // single write, empty drops right after the edge
    step(1, 0, 1, $urandom); idle(3);               // single read: data appears right after the edge, FIFO empty again
    step(1, 1, 1, 8'hB2); idle(2);                  // simultaneous read+write on an empty FIFO: write only
    step(1, 1, 1, 8'hC3); step(1, 1, 1, 8'hD4); step(1, 0, 0, 8'h00); idle(2);   // both at level 1
    read_n(4); idle(2);

    // ---- fill to full, keep trying to write, then drain, keep trying to read; repeated (pointer wrap) ----
    for (k = 0; k < 6; k++) begin
      write_n(16 + k);                              // 16 fills it; the extra attempts must be ignored
      idle(2);
      read_n(16 + k);                               // all 16 words come out in order; extra attempts ignored
      idle(1 + k);
    end
    // fill with 1-cycle gaps, drain with gaps
    for (k = 0; k < 20; k++) begin write_n(1); idle(1); end
    for (k = 0; k < 20; k++) begin read_n(1); idle(1); end

    // ---- simultaneous read & write at specific levels ----
    for (lvl = 0; lvl <= 16; lvl++) begin
      do_reset(1, 0);
      write_n(lvl);
      both_n(4);                                    // level lvl: both active (at 0: write only, at 16: read only first)
      idle(1);
      read_n(20);
      idle(1);
    end
    // steady state with both active at several levels for many cycles (pointers wrap many times)
    for (lvl = 0; lvl <= 16; lvl++) begin
      do_reset(1, 0);
      write_n(lvl);
      both_n(70);
      read_n(18);
    end
    // alternating one write / one read from several levels
    for (lvl = 0; lvl <= 16; lvl += 2) begin
      do_reset(1, 0);
      write_n(lvl);
      for (k = 0; k < 40; k++) begin step(1, 1, 0, $urandom); step(1, 0, 1, $urandom); end
      for (k = 0; k < 40; k++) begin step(1, 0, 1, $urandom); step(1, 1, 0, $urandom); end
      read_n(17);
    end

    // ---- resets in the middle of operation at various fill levels, various lengths, with and without winc/rinc active ----
    for (lvl = 0; lvl <= 16; lvl++) begin
      for (k = 1; k <= 3; k++) begin
        write_n(lvl); idle(1); read_n(lvl / 3);
        do_reset(k, (lvl + k) % 2);
        read_n(2); write_n(3); read_n(5); idle(2);
        do_reset(1, 1);
      end
    end
    // reset while a write+read is in flight, then immediately write after release
    for (k = 0; k < 40; k++) begin
      rand_n(10 + k, 90, 20);
      step(0, 1, 1, $urandom);
      step(1, 1, 0, $urandom); step(1, 1, 1, $urandom); read_n(3); idle(1);
    end

    // ---- long random phase with varying write/read probabilities and occasional resets ----
    for (seg = 0; seg < 320; seg++) begin
      lvl = $urandom % 12;
      rand_n(30 + ($urandom % 100), pwt[lvl], prt[lvl]);
      if (($urandom % 6) == 0) begin
        do_reset(1 + ($urandom % 3), $urandom % 2);
      end
      if (($urandom % 15) == 0) begin write_n(40); end     // force full
      if (($urandom % 15) == 0) begin read_n(40); end      // force empty
    end
    idle(4);
    @(posedge clk); #9;
    $display("coverage: full=%0d empty=%0d write_blocked=%0d read_blocked=%0d both=%0d", cov_full, cov_empty, cov_wblk, cov_rblk, cov_both);
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // watchdog (the stimulus never waits on the DUT, so this must never fire)
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
