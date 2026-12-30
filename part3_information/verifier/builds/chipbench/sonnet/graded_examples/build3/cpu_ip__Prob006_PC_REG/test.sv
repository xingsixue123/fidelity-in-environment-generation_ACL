`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg         rst;
  reg  [5:0]  stall;
  reg         flush;
  reg  [31:0] new_pc;
  reg         branch_flag_i;
  reg  [31:0] branch_target_address_i;
  wire [31:0] pc_ref, pc_dut;
  wire        ce_ref, ce_dut;

  RefModule u_ref (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                   .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                   .pc(pc_ref), .ce(ce_ref));
  TopModule u_dut (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                   .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                   .pc(pc_dut), .ce(ce_dut));

  integer errors = 0;
  integer samples = 0;

  // reference bits that are X/Z are don't-care; a candidate X/Z on a known reference bit is a mismatch
  function automatic bit same(input [32:0] r, input [32:0] d);
    integer i;
    begin
      if (^r !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 33; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({ce_ref, pc_ref}, {ce_dut, pc_dut})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst=%b stall=%b flush=%b new_pc=%h br=%b tgt=%h ref(pc=%h ce=%b) dut(pc=%h ce=%b)",
                   $time, rst, stall, flush, new_pc, branch_flag_i, branch_target_address_i, pc_ref, ce_ref, pc_dut, ce_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  // one clock cycle of stimulus: wait for the edge, then change inputs at +2
  task automatic step(input r, input [5:0] st, input fl, input [31:0] npc, input br, input [31:0] tgt);
    begin
      @(posedge clk); #2;
      rst = r; stall = st; flush = fl; new_pc = npc; branch_flag_i = br; branch_target_address_i = tgt;
    end
  endtask

  // same, but rst additionally glitches high between two clock edges (+2 .. +6) while the registered rst value stays r
  task automatic step_glitch(input r, input [5:0] st, input fl, input [31:0] npc, input br, input [31:0] tgt);
    begin
      @(posedge clk); #2;
      rst = 1'b1; stall = st; flush = fl; new_pc = npc; branch_flag_i = br; branch_target_address_i = tgt;
      #4 rst = r;
    end
  endtask

  reg [31:0] seed = 32'h0c0ffee1;
  function automatic [31:0] rnd_addr(input integer dummy);
    reg [31:0] x;
    begin
      x = $random(seed);
      case ($random(seed) & 15)
        0: rnd_addr = 32'h0000_0000;
        1: rnd_addr = 32'hffff_fffc;
        2: rnd_addr = 32'hffff_fffd;
        3: rnd_addr = 32'hffff_ffff;
        4: rnd_addr = 32'h7fff_fffc;
        5: rnd_addr = 32'h8000_0000;
        6: rnd_addr = {16'd0, x[15:0]};
        7: rnd_addr = {x[31:2], 2'b00};
        8: rnd_addr = {x[31:2], 2'b00} & 32'h0000_0fff;
        9: rnd_addr = 32'hffff_fff8 + (x & 32'h7);
        default: rnd_addr = x;
      endcase
    end
  endfunction

  // random phase with per-mille / percent probabilities
  integer rst_left;
  task automatic rand_phase(input integer n, input integer p_rst, input integer p_flush, input integer p_stall0,
                            input integer p_branch, input integer stall_hi_mode);
    integer c, r100;
    reg [5:0] st;
    reg r;
    begin
      rst_left = 0;
      for (c = 0; c < n; c = c + 1) begin
        if (rst_left > 0) begin r = 1'b1; rst_left = rst_left - 1; end
        else if ((($random(seed) & 32'h7fffffff) % 1000) < p_rst) begin r = 1'b1; rst_left = $random(seed) & 3; end
        else r = 1'b0;
        st = $random(seed);
        if (stall_hi_mode == 1) st[5:1] = 5'd0;
        if (stall_hi_mode == 2) st[5:1] = 5'h1f;
        st[0] = ((($random(seed) & 32'h7fffffff) % 100) < p_stall0);
        step(r, st,
             ((($random(seed) & 32'h7fffffff) % 100) < p_flush),
             rnd_addr(0),
             ((($random(seed) & 32'h7fffffff) % 100) < p_branch),
             rnd_addr(0));
      end
    end
  endtask

  integer k;
  initial begin
    rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;

    // ---- initial reset (several cycles; other inputs active) ----
    step(1, 6'b000000, 0, 32'h0000_0000, 0, 32'h0);
    step(1, 6'b000000, 1, 32'h1111_1110, 1, 32'h2222_2220);
    step(1, 6'b000001, 0, 32'h0000_0000, 1, 32'h3333_3330);
    // ---- first cycles after reset: ce goes high one edge after rst low; pc cleared at that edge (flush/branch ignored there)
    step(0, 6'b000000, 1, 32'h0000_0100, 1, 32'h0000_0200);   // ce==0 at this edge -> pc stays 0
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);                   // pc 0 -> 0 (first count edge after ce==1)... then +4 each
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    // ---- plain counting, stall (other bits irrelevant), branch, flush ----
    step(0, 6'b000001, 0, 32'h0, 0, 32'h0);         // hold
    step(0, 6'b000001, 0, 32'h0, 0, 32'h0);         // hold
    step(0, 6'b000001, 0, 32'h0, 1, 32'hdead_bee0); // branch during stall: not taken
    step(0, 6'b111111, 0, 32'h0, 1, 32'hdead_bee0); // branch during stall: not taken
    step(0, 6'b111110, 0, 32'h0, 0, 32'h0);         // stall[0]=0 -> count
    step(0, 6'b111110, 0, 32'h0, 1, 32'h0000_1000); // branch taken
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);         // count
    step(0, 6'b000001, 1, 32'h0000_2000, 0, 32'h0); // flush during stall: taken
    step(0, 6'b000001, 0, 32'h0, 0, 32'h0);         // hold at new_pc
    step(0, 6'b000001, 1, 32'h0000_3000, 1, 32'h0000_4000); // flush + branch + stall: new_pc
    step(0, 6'b000000, 1, 32'h0000_5000, 1, 32'h0000_6000); // flush + branch (no stall): new_pc
    step(0, 6'b100000, 0, 32'h0, 1, 32'h0000_7000);         // only stall[5] set: branch taken
    step(0, 6'b000010, 0, 32'h0, 0, 32'h0);                 // only stall[1]: counts
    step(0, 6'b000010, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 1, 32'h0000_0000, 0, 32'h0);         // flush to 0
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    // ---- wraparound ----
    step(0, 6'b000000, 1, 32'hffff_fff8, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);                 // fffffffc
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);                 // 0
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);                 // 4
    step(0, 6'b000000, 1, 32'hffff_fffd, 0, 32'h0);         // unaligned
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 1, 32'h8000_0001);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    // ---- reset in the middle of operation (pc non-zero) ----
    // single-cycle reset pulse: edge A (rst=1, ce still 1) -> pc keeps normal behaviour, ce -> 0
    step(1, 6'b000000, 0, 32'h0, 0, 32'h0);                 // A: pc advances
    step(0, 6'b000000, 1, 32'h0000_0abc, 1, 32'h0000_0def); // B: ce==0 -> pc cleared, flush/branch ignored; ce -> 1
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);                 // C: normal (pc 0 -> 4)
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 1, 32'h0000_0400, 0, 32'h0);
    // reset with flush at edge A -> new_pc taken at A, cleared at B
    step(1, 6'b000000, 1, 32'h0000_0500, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    // reset with branch at edge A
    step(1, 6'b000000, 0, 32'h0, 1, 32'h0000_0600);
    step(0, 6'b000001, 0, 32'h0, 0, 32'h0);                 // B: cleared even though stalled
    step(0, 6'b000001, 0, 32'h0, 0, 32'h0);                 // stalled hold at 0
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    // reset with stall at edge A: pc holds, then cleared
    step(0, 6'b000000, 1, 32'h0000_0700, 0, 32'h0);
    step(1, 6'b000001, 0, 32'h0, 0, 32'h0);                 // A: stalled -> hold at 0x700
    step(0, 6'b000001, 0, 32'h0, 0, 32'h0);                 // B: cleared
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    // multi-cycle reset with activity
    step(0, 6'b000000, 1, 32'h0000_0800, 0, 32'h0);
    step(1, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(1, 6'b000000, 1, 32'h0000_0900, 1, 32'h0000_0a00);
    step(1, 6'b000000, 1, 32'h0000_0900, 1, 32'h0000_0a00);
    step(1, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 1, 32'h0000_0b00, 0, 32'h0);        // ce==0 -> cleared
    step(0, 6'b000000, 1, 32'h0000_0c00, 0, 32'h0);        // flush now effective
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    // rst glitch between clock edges must not affect ce (it changes only at a clock edge)
    step_glitch(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step_glitch(0, 6'b000000, 1, 32'h0000_0d00, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    // rst released between edges (rst high at the edge, low before the next) / alternating reset every cycle
    for (k = 0; k < 6; k = k + 1) step(k[0], 6'b000000, k[1], 32'h0000_0e00 + k*4, k[2], 32'h0000_0f00);
    for (k = 0; k < 6; k = k + 1) step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    // long stall then release
    step(0, 6'b000001, 1, 32'h0000_1230, 0, 32'h0);
    for (k = 0; k < 8; k = k + 1) step(0, 6'b000001 | (k << 1), 0, 32'h0, k[0], 32'h0000_9990 + k);
    for (k = 0; k < 8; k = k + 1) step(0, k << 1, 0, 32'h0, k[0], 32'h0000_8880 + k);

    // ---- random phases (several mixes) ----
    rand_phase(1500, 10, 15, 30, 25, 0);
    rand_phase(1500, 0, 10, 20, 30, 1);    // no reset, stall[5:1]=0
    rand_phase(1500, 0, 10, 20, 30, 2);    // no reset, stall[5:1]=1
    rand_phase(1500, 30, 30, 50, 50, 0);   // frequent resets / flushes
    rand_phase(1500, 5, 3, 10, 40, 0);     // rare flush, frequent branches
    rand_phase(1500, 2, 0, 5, 5, 0);       // no flush, mostly counting
    rand_phase(1500, 5, 40, 70, 40, 0);    // stall-heavy with flush
    rand_phase(2000, 15, 20, 30, 30, 0);

    // ---- finish ----
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(1, 6'b000000, 0, 32'h0, 0, 32'h0);
    step(0, 6'b000000, 0, 32'h0, 0, 32'h0);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
