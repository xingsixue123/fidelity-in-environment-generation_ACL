// Testbench: simplified 16-bit multi-cycle CPU (cpu_top).
//
// Instruction stream: a golden ISA model (in tb) creates the n-th instruction when it is first fetched (constrained random, depends on the
// golden register state) and records the expected fetch address, data access, WWD value, next PC. The same record feeds two bus/memory models
// (tb_env): one for RefModule, one for TopModule. The memory answers with a per-access random latency (inputReady is high for exactly one
// cycle, together with the data it drives).
//
// What is checked (cycle based, sampled P+2 after every edge and P+8 before the next one):
//   * fetch: readM=1, address=PC, num_inst=#completed instructions, output_port=z
//   * non-memory instruction (specified exactly): one EXEC cycle after the capture edge with readM=0, address=PC (WWD: output_port=rs value),
//     then the next fetch starts at the very next edge with num_inst incremented and address=next PC
//   * LWD/SWD (timing of the stages is not specified): after capture 0..3 cycles with readM=0, then readM=1 (SWD: readM 0 or 1) with address=ALU result until
//     inputReady; SWD must drive the store data on `data` in the inputReady cycle; then 0..3 cycles readM=0, then the next fetch;
//     num_inst is n until the access ends and n+1 at the latest when the next fetch starts
//   * output_port is z except in the WWD execute cycle; reset_n is asynchronous: readM=0, num_inst=0, output_port=z right after assertion
//   * for programs without memory instructions RefModule is additionally compared cycle by cycle (readM, address, num_inst, output_port)
// Not stimulated (undefined by the prompt / quirks of the provided modules): RWD, HLT, ENI, DSI, unknown opcodes/functions, BGZ/BLZ with a
// negative register (provided ALU compares unsigned), I-type instructions whose low 6 bits equal 28 (provided Control clears RegWrite).
module tb_env #(parameter IS_DUT = 1, parameter [31:0] SEED = 32'h2468ace1) (
    input clk, input reset_n,
    input readM, input [15:0] address, input [15:0] num_inst, input [15:0] output_port,
    output reg inputReady,
    inout [15:0] data);

  reg drv_en = 0;
  reg [15:0] drv_val = 0;
  assign data = drv_en ? drv_val : 16'bz;

  integer err = 0, smp = 0;
  localparam ST_RST = 0, ST_REL = 1, ST_FETCH = 2, ST_EXEC = 3, ST_PREMEM = 4, ST_MEM = 5, ST_GAP2 = 6, ST_DEAD = 7;
  integer st = ST_RST;
  integer cur = 0, gcnt = 0, nrel = 0;
  reg ack_last = 0, ack_prev = 0, ack_now = 0, acc_started = 0;
  integer wait_cnt = 0;
  reg [31:0] lfsr = SEED;
  reg o_readM; reg [15:0] o_addr, o_num, o_port;
  initial inputReady = 0;

  task chk(input cond, input [127:0] what);
    begin
      smp = smp + 1;
      if (!cond) begin
        err = err + 1;
        if (err <= 6 && IS_DUT)
          $display("MISMATCH(%0s) t=%0t cur=%0d st=%0d: readM=%b addr=%h num=%h port=%h data=%h | rec pc=%h ir=%h kind=%0d maddr=%h val=%h",
                   what, $time, cur, st, readM, address, num_inst, output_port, data,
                   tb.rec_pc[cur], tb.rec_ir[cur], tb.rec_kind[cur], tb.rec_maddr[cur], tb.rec_val[cur]);
        if (err <= 6 && !IS_DUT)
          $display("REF-ENV MISMATCH(%0s) t=%0t cur=%0d st=%0d: readM=%b addr=%h num=%h port=%h", what, $time, cur, st, readM, address, num_inst, output_port);
        st = ST_DEAD;
      end
    end
  endtask

  task pick_lat;
    integer r;
    begin
      lfsr = lfsr * 32'd1664525 + 32'd1013904223;
      r = (lfsr >> 16) % 100;
      case (tb.lat_mode)
        0: wait_cnt = (r < 35) ? 0 : (r < 65) ? 1 : (r < 80) ? 2 : (r < 92) ? 3 : 4 + (r % 4);
        1: wait_cnt = 0;
        2: wait_cnt = 1;
        3: wait_cnt = 5 + (r % 8);
        default: wait_cnt = (r < 50) ? 0 : 3;
      endcase
    end
  endtask

  // ------------------------------------------------------------------ reset handling
  always @(negedge reset_n) begin
    st = ST_RST; inputReady = 0; drv_en = 0; acc_started = 0; ack_last = 0; ack_now = 0; lfsr = SEED;
    #1;
    chk(readM === 1'b0 && num_inst === 16'd0 && output_port === 16'bz, "reset-async");
    if (st == ST_DEAD) st = ST_RST;
  end
  always @(posedge reset_n) begin
    if (st == ST_RST || st == ST_DEAD) st = ST_REL;
  end

  // ------------------------------------------------------------------ per-cycle process
  // start of the data access phase: LWD needs readM=1 (prompt: "assert readM for LWD"); for SWD the prompt says "assert ... MemWrite" and the
  // interface has no write strobe, so readM may be 0 or 1 and the phase is recognised by address == ALU result
  wire mem_phase_started = (tb.rec_kind[cur] == 2) ? (address === tb.rec_maddr[cur]) : (readM === 1'b1);

  task observe;
    begin
      o_readM = readM; o_addr = address; o_num = num_inst; o_port = output_port;
      ack_prev = ack_last; ack_last = 0;
      case (st)
        ST_REL: begin cur = tb.seg_base; tb.need_rec(cur); st = ST_FETCH; end
        ST_FETCH: if (ack_prev) begin
                    if (tb.rec_kind[cur] == 0) st = ST_EXEC;
                    else if (mem_phase_started) st = ST_MEM;
                    else begin st = ST_PREMEM; gcnt = 1; end
                  end
        ST_EXEC: begin cur = cur + 1; tb.need_rec(cur); st = ST_FETCH; end
        ST_PREMEM: if (mem_phase_started) st = ST_MEM; else gcnt = gcnt + 1;
        ST_MEM: if (ack_prev) begin
                  if (readM === 1'b1) begin cur = cur + 1; tb.need_rec(cur); st = ST_FETCH; end
                  else begin st = ST_GAP2; gcnt = 1; end
                end
        ST_GAP2: if (readM === 1'b1) begin cur = cur + 1; tb.need_rec(cur); st = ST_FETCH; end
                 else gcnt = gcnt + 1;
        default: ;
      endcase
      nrel = cur - tb.seg_base;
      case (st)
        ST_FETCH:  chk(o_readM === 1'b1 && o_addr === tb.rec_pc[cur] && o_num === nrel && o_port === 16'bz, "fetch");
        ST_EXEC:   chk(o_readM === 1'b0 && o_addr === tb.rec_pc[cur] && o_num === nrel &&
                       o_port === (tb.rec_wwd[cur] ? tb.rec_val[cur] : 16'bz), "exec");
        ST_PREMEM: chk(o_readM === 1'b0 && o_num === nrel && o_port === 16'bz && gcnt <= 4, "premem");
        ST_MEM:    chk((tb.rec_kind[cur] == 2 ? (o_readM === 1'b0 || o_readM === 1'b1) : (o_readM === 1'b1)) &&
                       o_addr === tb.rec_maddr[cur] && o_num === nrel && o_port === 16'bz, "mem");
        ST_GAP2:   chk(o_readM === 1'b0 && (o_num === nrel || o_num === nrel + 1) && o_port === 16'bz && gcnt <= 4, "gap2");
        default: ;
      endcase
    end
  endtask

  task react;       // memory model, P+3
    begin
      inputReady = 1'b0; drv_en = 1'b0; ack_now = 0;
      if (st == ST_FETCH || st == ST_MEM) begin
        if (!acc_started) begin acc_started = 1; pick_lat; end
        if (wait_cnt == 0) begin
          inputReady = 1'b1; ack_now = 1; acc_started = 0;
          if (st == ST_FETCH) begin drv_en = 1; drv_val = tb.rec_ir[cur]; end
          else if (tb.rec_kind[cur] == 1) begin drv_en = 1; drv_val = tb.rec_val[cur]; end
        end else wait_cnt = wait_cnt - 1;
      end else acc_started = 0;
      ack_last = ack_now;
    end
  endtask

  task precheck;    // P+8
    begin
      if (st == ST_FETCH || st == ST_EXEC || st == ST_PREMEM || st == ST_MEM || st == ST_GAP2) begin
        if (ack_now) begin
          if (st == ST_FETCH) chk(data === tb.rec_ir[cur], "data-fetch");
          else if (tb.rec_kind[cur] == 1) chk(data === tb.rec_val[cur], "data-load");
          else chk(data === tb.rec_val[cur], "data-store");
        end else
          chk(readM === o_readM && address === o_addr && num_inst === o_num && output_port === o_port, "stable");
      end
    end
  endtask

  always @(posedge clk) begin
    #2;
    if (!reset_n) chk(readM === 1'b0 && num_inst === 16'd0 && output_port === 16'bz, "in-reset");
    else if (st != ST_DEAD && st != ST_RST) observe;
    #1;
    if (reset_n) react;
    #5;
    if (reset_n) precheck;
  end
endmodule

module tb;
  // ------------------------------------------------------------------ clock / reset
  reg clk = 0;
  always #5 clk = ~clk;                 // rising edges at 5, 15, 25, ...
  reg reset_n = 1;

  integer errors = 0, samples = 0;

  // ------------------------------------------------------------------ golden model / instruction generator
  localparam MAXREC = 120000;
  reg [15:0] rec_pc    [0:MAXREC-1];
  reg [15:0] rec_ir    [0:MAXREC-1];
  reg [1:0]  rec_kind  [0:MAXREC-1];     // 0 other, 1 LWD, 2 SWD
  reg        rec_wwd   [0:MAXREC-1];
  reg [15:0] rec_val   [0:MAXREC-1];     // WWD value / load data / store data
  reg [15:0] rec_maddr [0:MAXREC-1];
  integer gen_count = 0, seg_base = 0;
  reg [15:0] g_r [0:3];
  reg [15:0] g_pc = 0;
  reg [15:0] dmem [0:65535];
  integer mem_en = 0;          // LWD/SWD allowed
  integer lat_mode = 0;
  reg [15:0] fq [0:15];
  integer fq_n = 0, fq_i = 0;
  integer k0;

  initial begin
    for (k0 = 0; k0 < 65536; k0 = k0 + 1) dmem[k0] = (k0 * 16'h9E37 + 16'h1234) ^ (k0 >> 3);
    g_r[0] = 0; g_r[1] = 0; g_r[2] = 0; g_r[3] = 0;
  end

  task golden_reset;
    begin
      seg_base = gen_count; g_pc = 16'd0;
      g_r[0] = 0; g_r[1] = 0; g_r[2] = 0; g_r[3] = 0;
      fq_n = 0; fq_i = 0;
    end
  endtask

  task gen_one;
    integer sel, idx;
    reg ok;
    reg [3:0] op; reg [1:0] rs, rt, rd; reg [7:0] im; reg [5:0] fn; reg [11:0] tg;
    reg [15:0] ir, a, b, simm, ea, npc;
    begin
      idx = gen_count;
      ok = 0;
      ir = 0;
      if (fq_i == fq_n && ($urandom % 70) == 0) begin
        // directed sequences: jump to the last word of a 4K page / of the address space
        fq_i = 0;
        if (($urandom % 2) == 0) begin
          fq[0] = 16'h6110;                                  // LHI r1,0x10   -> 0x1000
          fq[1] = 16'h45FF;                                  // ADI r1,r1,-1  -> 0x0FFF
          fq[2] = {4'hF, 2'd1, 2'd0, 2'd0, 6'd25};           // JPR r1
          fq[3] = (($urandom % 2) == 0) ? 16'h9234 : 16'hA2BC;   // JMP / JAL at 0x0FFF
          fq_n = 4;
        end else begin
          fq[0] = 16'h62FF;                                  // LHI r2,0xFF   -> 0xFF00
          fq[1] = 16'h5AFF;                                  // ORI r2,r2,0xFF (sign extended) -> 0xFFFF
          fq[2] = {4'hF, 2'd2, 2'd0, 2'd0, ((($urandom % 2) == 0) ? 6'd25 : 6'd26)};   // JPR / JRL r2  -> PC = 0xFFFF
          case ($urandom % 4)
            0: fq[3] = 16'hA123;                             // JAL at 0xFFFF
            1: fq[3] = {4'hF, 2'd2, 2'd1, 2'd3, 6'd26};      // JRL at 0xFFFF
            2: fq[3] = {4'h1, 2'd2, 2'd2, 8'h05};            // BEQ r2,r2,+5 at 0xFFFF
            default: fq[3] = {4'hF, 2'd1, 2'd2, 2'd3, 6'd0}; // ADD at 0xFFFF
          endcase
          fq_n = 4;
        end
      end
      while (!ok) begin
        if (fq_i < fq_n) begin
          ir = fq[fq_i]; fq_i = fq_i + 1; ok = 1;
        end else begin
          sel = $urandom % 100;
          rs = $urandom; rt = $urandom; rd = $urandom; im = $urandom; tg = $urandom;
          if (($urandom % 4) == 0) im = (($urandom % 17) - 8);
          op = 4'd4; fn = 0;
          if (sel < 15)       begin op = 4'd15; fn = $urandom % 8; end
          else if (sel < 20)  begin op = 4'd15; fn = 6'd28; end
          else if (sel < 22)  begin op = 4'd15; fn = 6'd25; end
          else if (sel < 25)  begin op = 4'd15; fn = 6'd26; end
          else if (sel < 35)  op = 4'd4;
          else if (sel < 40)  op = 4'd5;
          else if (sel < 45)  op = 4'd6;
          else if (sel < 53)  op = mem_en ? 4'd7 : 4'd4;
          else if (sel < 61)  op = mem_en ? 4'd8 : 4'd5;
          else if (sel < 67)  op = 4'd0;
          else if (sel < 73)  op = 4'd1;
          else if (sel < 77)  op = 4'd2;
          else if (sel < 80)  op = 4'd3;
          else if (sel < 86)  op = 4'd9;
          else if (sel < 90)  op = 4'd10;
          else begin op = 4'd15; fn = $urandom % 8; end
          if ((op == 4'd0 || op == 4'd1) && ($urandom % 100) < 35) rt = rs;
          if (op == 4'd15) ir = {op, rs, rt, rd, fn};
          else if (op == 4'd9 || op == 4'd10) ir = {op, tg};
          else ir = {op, rs, rt, im};
          ok = 1;
          // constraints
          if ((op == 4'd4 || op == 4'd5 || op == 4'd6 || op == 4'd7 || op == 4'd10) && ir[5:0] == 6'd28) ok = 0;
          if ((op == 4'd2 || op == 4'd3) && g_r[rs][15]) ok = 0;
          if (op == 4'd8 && (g_r[rs] + {{8{im[7]}}, im}) == g_pc) ok = 0;   // SWD address must differ from the PC (phase recognition)
        end
      end
      op = ir[15:12]; rs = ir[11:10]; rt = ir[9:8]; rd = ir[7:6]; im = ir[7:0]; fn = ir[5:0];
      a = g_r[rs]; b = g_r[rt]; simm = {{8{im[7]}}, im};
      rec_pc[idx] = g_pc; rec_ir[idx] = ir; rec_kind[idx] = 0; rec_wwd[idx] = 0; rec_val[idx] = 0; rec_maddr[idx] = 0;
      npc = g_pc + 16'd1;
      case (op)
        4'd15: case (fn)
                 6'd0:  g_r[rd] = a + b;
                 6'd1:  g_r[rd] = a - b;
                 6'd2:  g_r[rd] = a & b;
                 6'd3:  g_r[rd] = a | b;
                 6'd4:  g_r[rd] = ~a;
                 6'd5:  g_r[rd] = ~a + 16'd1;
                 6'd6:  g_r[rd] = a << 1;
                 6'd7:  g_r[rd] = {a[15], a[15:1]};
                 6'd25: npc = a;
                 6'd26: begin g_r[rd] = g_pc + 16'd1; npc = a; end
                 6'd28: begin rec_wwd[idx] = 1; rec_val[idx] = a; end
                 default: ;
               endcase
        4'd4:  g_r[rt] = a + simm;
        4'd5:  g_r[rt] = a | simm;
        4'd6:  g_r[rt] = {im, 8'h00};
        4'd7:  begin ea = a + simm; rec_kind[idx] = 1; rec_maddr[idx] = ea; rec_val[idx] = dmem[ea]; g_r[rt] = dmem[ea]; end
        4'd8:  begin ea = a + simm; rec_kind[idx] = 2; rec_maddr[idx] = ea; rec_val[idx] = b; dmem[ea] = b; end
        4'd0:  if (a != b) npc = g_pc + simm;
        4'd1:  if (a == b) npc = g_pc + simm;
        4'd2:  if (a != 16'd0) npc = g_pc + simm;     // register is non-negative here
        4'd3:  ;                                     // BLZ: register is non-negative -> never taken
        4'd9:  npc = {g_pc[15:12], ir[11:0]};
        4'd10: begin g_r[3] = g_pc + 16'd1; npc = {g_pc[15:12], ir[11:0]}; end
        default: ;
      endcase
      g_pc = npc;
      gen_count = gen_count + 1;
    end
  endtask

  task need_rec(input integer idx);
    begin
      while (gen_count <= idx) gen_one;
    end
  endtask

  // ------------------------------------------------------------------ DUT / reference and their bus environments
  wire readM_r, readM_d, rdy_r, rdy_d;
  wire [15:0] addr_r, addr_d, num_r, num_d, port_r, port_d, bus_r, bus_d;

  RefModule good1 (.readM(readM_r), .address(addr_r), .data(bus_r), .inputReady(rdy_r), .reset_n(reset_n), .clk(clk),
                   .num_inst(num_r), .output_port(port_r));
  TopModule top_module1 (.readM(readM_d), .address(addr_d), .data(bus_d), .inputReady(rdy_d), .reset_n(reset_n), .clk(clk),
                         .num_inst(num_d), .output_port(port_d));

  tb_env #(.IS_DUT(0)) env_r (.clk(clk), .reset_n(reset_n), .readM(readM_r), .address(addr_r), .num_inst(num_r),
                              .output_port(port_r), .inputReady(rdy_r), .data(bus_r));
  tb_env #(.IS_DUT(1)) env_d (.clk(clk), .reset_n(reset_n), .readM(readM_d), .address(addr_d), .num_inst(num_d),
                              .output_port(port_d), .inputReady(rdy_d), .data(bus_d));

  // lockstep comparison against the reference (only used for programs without memory instructions)
  integer lock_en = 0, lock_err = 0, lock_smp = 0;
  reg rel_seen = 0;
  always @(posedge clk) rel_seen <= reset_n;
  always @(posedge clk) begin
    #2;
    if (lock_en && reset_n && rel_seen) begin
      lock_smp = lock_smp + 1;
      if ({readM_r, addr_r, num_r, port_r} !== {readM_d, addr_d, num_d, port_d}) begin
        lock_err = lock_err + 1;
        if (lock_err <= 5)
          $display("LOCKSTEP MISMATCH t=%0t: ref readM=%b addr=%h num=%h port=%h | dut readM=%b addr=%h num=%h port=%h",
                   $time, readM_r, addr_r, num_r, port_r, readM_d, addr_d, num_d, port_d);
      end
    end
  end

  // ------------------------------------------------------------------ control
  integer seg, ncyc, c, hold_kind;
  task do_reset(input integer kind);    // kind 0: glitch (no clock edge inside), 1: one edge, 2: several edges
    begin
      @(posedge clk); #(3 + ($urandom % 3));            // P+3 .. P+5, never at an edge
      golden_reset;
      reset_n = 0;
      if (kind == 0) #1;
      else if (kind == 1) #10;
      else #(25 + ($urandom % 20));
      // release away from clock edges
      while (((($time - 5) % 10) < 2) || ((($time - 5) % 10) > 7)) #1;
      reset_n = 1;
    end
  endtask

  task run_segment(input integer cycles);
    begin
      repeat (cycles) @(posedge clk);
    end
  endtask

  initial begin
    reset_n = 1;
    #1 reset_n = 0;
    golden_reset;
    #17;
    reset_n = 1;
    // ---- phase A: no memory instructions, lockstep against the reference
    mem_en = 0; lock_en = 1;
    for (seg = 0; seg < 36; seg = seg + 1) begin
      lat_mode = seg % 5;
      ncyc = 120 + ($urandom % 700);
      run_segment(ncyc);
      do_reset(seg % 3);
      #20;
    end
    lock_en = 0;
    // ---- phase B: full instruction mix
    mem_en = 1;
    for (seg = 0; seg < 75; seg = seg + 1) begin
      lat_mode = seg % 5;
      ncyc = 200 + ($urandom % 1100);
      run_segment(ncyc);
      do_reset(seg % 3);
      #20;
    end
    run_segment(400);
    $finish;
  end

  final begin
    errors = env_d.err + lock_err;
    samples = env_d.smp + lock_smp;
    $display("Hint: instructions generated %0d, dut env mismatches %0d (of %0d checks), lockstep mismatches %0d (of %0d), ref-env mismatches %0d",
             gen_count, env_d.err, env_d.smp, lock_err, lock_smp, env_r.err);
    $display("Mismatches: %1d in %1d samples", errors, samples);
  end

  initial begin
    #300000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
