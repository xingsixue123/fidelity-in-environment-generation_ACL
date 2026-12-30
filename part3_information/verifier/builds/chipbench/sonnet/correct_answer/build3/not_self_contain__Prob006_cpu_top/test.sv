`timescale 1ns/1ps
// Testbench for the 16-bit multi-cycle CPU (TopModule vs RefModule).
//  * One behavioural memory per CPU (mem_r for RefModule, mem_d for TopModule), identical contents.
//  * The handshake (inputReady, whether the memory drives the bus, latency) is a deterministic function of the
//    reference model's state and of tb-internal pseudo random generators only, so the stimulus never depends on the DUT.
//    The data values driven on each bus come from that CPU's own memory, addressed by that CPU's own address output;
//    stores are committed from that CPU's own address/data.
//  * Outputs are compared four times per clock cycle (posedge+2/+4/+7/+9) with !==.
//  * Inputs from the memory model change at posedge+1, reset at other offsets inside the cycle (asynchronous reset).
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

  reg  reset_n;
  reg  inputReady;

  wire        readM_r, readM_d;
  wire [15:0] addr_r, addr_d;
  wire [15:0] num_r,  num_d;
  wire [15:0] op_r,   op_d;
  tri  [15:0] data_r, data_d;

  reg         drv_en;
  reg  [15:0] drv_val_r, drv_val_d;
  assign data_r = drv_en ? drv_val_r : 16'bz;
  assign data_d = drv_en ? drv_val_d : 16'bz;

  RefModule ref_i (.readM(readM_r), .address(addr_r), .data(data_r), .inputReady(inputReady),
                   .reset_n(reset_n), .clk(clk), .num_inst(num_r), .output_port(op_r));
  TopModule dut_i (.readM(readM_d), .address(addr_d), .data(data_d), .inputReady(inputReady),
                   .reset_n(reset_n), .clk(clk), .num_inst(num_d), .output_port(op_d));

  // ------------------------------------------------------------------------------------------------------------
  // memories
  // ------------------------------------------------------------------------------------------------------------
  reg [15:0] mem_r [0:65535];
  reg [15:0] mem_d [0:65535];
  reg        prot  [0:65535];     // program words are write protected (random stores can not destroy the program)

  function [15:0] hash16(input [15:0] a);
    reg [31:0] x;
    begin
      x = {16'h0, a} * 32'h9E3779B1 + 32'h7F4A7C15;
      x = x ^ (x >> 15);
      x = x * 32'h85EBCA6B;
      x = x ^ (x >> 13);
      hash16 = x[15:0] ^ x[31:16];
    end
  endfunction

  // ------------------------------------------------------------------------------------------------------------
  // pseudo random generators (own xorshift, deterministic)
  // ------------------------------------------------------------------------------------------------------------
  reg [31:0] pr_s = 32'hC0FFEE11;      // program generator
  reg [31:0] lt_s = 32'h1BADB002;      // latency generator
  reg [31:0] rs_s = 32'h2545F491;      // reset / run-length generator

  function [31:0] prnd(input integer dummy);
    reg [31:0] x;
    begin
      x = pr_s; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); pr_s = x; prnd = x;
    end
  endfunction
  function [31:0] lrnd(input integer dummy);
    reg [31:0] x;
    begin
      x = lt_s; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); lt_s = x; lrnd = x;
    end
  endfunction
  function [31:0] rrnd(input integer dummy);
    reg [31:0] x;
    begin
      x = rs_s; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); rs_s = x; rrnd = x;
    end
  endfunction
  function integer pr_range(input integer lo, input integer hi);
    reg [31:0] x;
    begin
      x = prnd(0);
      pr_range = lo + ((x >> 3) % (hi - lo + 1));
    end
  endfunction
  function integer rr_range(input integer lo, input integer hi);
    reg [31:0] x;
    begin
      x = rrnd(0);
      rr_range = lo + ((x >> 3) % (hi - lo + 1));
    end
  endfunction
  function [1:0] jnk(input integer dummy);
    reg [31:0] x;
    begin x = prnd(0); jnk = x[12:11]; end
  endfunction

  // ------------------------------------------------------------------------------------------------------------
  // memory / handshake controller   (acts at posedge+1)
  // ------------------------------------------------------------------------------------------------------------
  integer fmode = 0, dmode = 0;     // latency modes for instruction fetches / data accesses
  integer cnt_wait = 0, lat_cur = 0;
  reg     cnt_new = 1'b1;

  function integer pick_lat(input integer mode);
    reg [31:0] x;
    begin
      x = lrnd(0);
      case (mode)
        0: pick_lat = 0;
        1: pick_lat = 1;
        2: pick_lat = 2;
        3: pick_lat = 3;
        4: pick_lat = x[9:8];                              // 0..3
        5: pick_lat = (x[10:8] == 3'd0) ? (1 + (x[15:12] % 7)) : 0;   // mostly 0, sometimes 1..7
        6: pick_lat = (x[9:8] == 2'd0) ? 0 : (x[10] ? 1 : 6);
        7: pick_lat = x[8];                                // 0..1
        8: pick_lat = 4 + x[10:8];                         // 4..11
        default: pick_lat = 0;
      endcase
    end
  endfunction

  reg ready_v, f_win, m_win;
  always @(posedge clk) begin
    #1;
    if (!reset_n) begin
      inputReady = 1'b0; drv_en = 1'b0; cnt_new = 1'b1;
    end else begin
      f_win = ref_i.dbg_fetch;
      m_win = ref_i.dbg_mem;
      if (f_win | m_win) begin
        if (cnt_new) begin
          lat_cur = pick_lat(f_win ? fmode : dmode);
          cnt_wait = 0; cnt_new = 1'b0;
        end
        ready_v = (cnt_wait >= lat_cur);
        if (ready_v) cnt_new = 1'b1; else cnt_wait = cnt_wait + 1;
      end else begin
        ready_v = 1'b0; cnt_new = 1'b1;
      end
      inputReady = ready_v;
      drv_en = ready_v & (f_win | (m_win & ref_i.dbg_lwd));
      if (drv_en) begin
        drv_val_r = mem_r[addr_r];
        drv_val_d = mem_d[addr_d];
      end
      if (ready_v & m_win & ref_i.dbg_swd) begin       // store acknowledged: commit what each CPU drives
        if (!prot[addr_r]) mem_r[addr_r] = data_r;
        if (!prot[addr_d]) mem_d[addr_d] = data_d;
      end
    end
  end
  // the memory is reset together with the CPU
  always @(negedge reset_n) begin
    inputReady = 1'b0; drv_en = 1'b0; cnt_new = 1'b1;
  end

  // ------------------------------------------------------------------------------------------------------------
  // comparison
  // ------------------------------------------------------------------------------------------------------------
  reg     chk_en = 1'b0;
  integer errors = 0, samples = 0;
  integer tb_prob = 0;

  task check;
    reg bad, halted, exm;
    begin
      if (chk_en) begin
        halted = ref_i.dbg_halt;           // HLT executing / halted: behaviour only partly specified
        exm    = ref_i.dbg_exec_mem;       // exec cycle of LWD/SWD: address/data not pinned down (readM is 0)
        bad = 1'b0;
        if (op_r !== op_d) bad = 1'b1;
        if (readM_r !== readM_d) bad = 1'b1;
        if (!halted) begin
          if (num_r !== num_d) bad = 1'b1;
          if (!exm) begin
            if (data_r !== data_d) bad = 1'b1;
            if (reset_n && (addr_r !== addr_d)) bad = 1'b1;   // address while in reset is not specified
          end
        end
        samples = samples + 1;
        if (bad) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t rst=%b readM %b/%b addr %h/%h data %h/%h num %h/%h outp %h/%h",
                     $time, reset_n, readM_r, readM_d, addr_r, addr_d, data_r, data_d, num_r, num_d, op_r, op_d);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #2 check;
    #2 check;
    #3 check;
    #2 check;
  end

  // reference-only sanity: the programs of this tb must never execute undefined instructions
  always @(posedge clk) begin
    #3;
    if (chk_en && ref_i.dbg_illegal) begin
      tb_prob = tb_prob + 1; errors = errors + 1;
      if (tb_prob <= 3) $display("TBPROBLEM illegal instruction %h executed at t=%0t", ref_i.dbg_ir, $time);
    end
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ------------------------------------------------------------------------------------------------------------
  // optional coverage report (+COV)
  // ------------------------------------------------------------------------------------------------------------
  integer cov_op [0:15];
  integer cov_fn [0:63];
  integer cov_bt [0:15];   // branch taken per opcode
  integer cov_bn [0:15];   // branch not taken per opcode
  integer cov_neg_shr = 0, cov_neg_br = 0, cov_ld_hi = 0, cov_commits = 0, cov_hlt = 0, cov_swd_val = 0;
  integer cci;
  initial begin
    for (cci = 0; cci < 16; cci = cci + 1) begin cov_op[cci] = 0; cov_bt[cci] = 0; cov_bn[cci] = 0; end
    for (cci = 0; cci < 64; cci = cci + 1) cov_fn[cci] = 0;
  end
  reg [15:0] cv_ir;
  always @(posedge clk) begin
    #3;
    if (chk_en && ref_i.dbg_commit) begin
      cv_ir = ref_i.dbg_ir;
      cov_commits = cov_commits + 1;
      cov_op[cv_ir[15:12]] = cov_op[cv_ir[15:12]] + 1;
      if (cv_ir[15:12] == 4'hF) cov_fn[cv_ir[5:0]] = cov_fn[cv_ir[5:0]] + 1;
      if (cv_ir[15:12] <= 4'd3) begin
        if (ref_i.dbg_taken) cov_bt[cv_ir[15:12]] = cov_bt[cv_ir[15:12]] + 1; else cov_bn[cv_ir[15:12]] = cov_bn[cv_ir[15:12]] + 1;
        if (ref_i.dbg_ra[15]) cov_neg_br = cov_neg_br + 1;
      end
      if (cv_ir[15:12] == 4'hF && cv_ir[5:0] == 6'd7 && ref_i.dbg_ra[15]) cov_neg_shr = cov_neg_shr + 1;
    end
    if (chk_en && ref_i.dbg_halt) cov_hlt = cov_hlt + 1;
  end
  final begin
    if ($test$plusargs("COV")) begin
      $display("COV commits=%0d halt_cycles=%0d negshr=%0d negbr=%0d", cov_commits, cov_hlt, cov_neg_shr, cov_neg_br);
      for (cci = 0; cci < 16; cci = cci + 1) $display("COV op %0d: %0d  taken %0d not %0d", cci, cov_op[cci], cov_bt[cci], cov_bn[cci]);
      for (cci = 0; cci < 32; cci = cci + 1) if (cov_fn[cci] != 0) $display("COV fn %0d: %0d", cci, cov_fn[cci]);
    end
  end

  // ------------------------------------------------------------------------------------------------------------
  // program emission helpers (write both memories)
  // ------------------------------------------------------------------------------------------------------------
  integer pp = 0;
  integer loaded [0:32767];
  integer nloaded = 0;

  // The provided Control computes RegWrite with  func==FUNC_WWD  (IR[5:0]==28) without looking at the opcode, so an
  // ADI/ORI/LHI/LWD/JAL whose low six bits are 28 would not write its register in a design that uses RegWrite as is.
  // The prompt does not settle this, so such instruction words are never executed (flagged here if one is generated).
  task emit(input [15:0] w);
    begin
      if ((w[15:12] == 4'd4 || w[15:12] == 4'd5 || w[15:12] == 4'd6 || w[15:12] == 4'd7 || w[15:12] == 4'd10) && w[5:0] == 6'd28) begin
        tb_prob = tb_prob + 1; errors = errors + 1;
        $display("TBPROBLEM word %h at %h has low bits 28", w, pp[15:0]);
      end
      mem_r[pp[15:0]] = w; mem_d[pp[15:0]] = w; prot[pp[15:0]] = 1'b1;
      if (nloaded < 32768) begin loaded[nloaded] = pp & 16'hFFFF; nloaded = nloaded + 1; end
      pp = (pp + 1) & 16'hFFFF;
    end
  endtask
  task prog_begin;
    integer i;
    begin
      for (i = 0; i < nloaded; i = i + 1) prot[loaded[i]] = 1'b0;
      nloaded = 0; pp = 0;
    end
  endtask
  task org(input integer a);
    begin pp = a & 16'hFFFF; end
  endtask

  task eR(input [5:0] fn, input [1:0] rs, input [1:0] rt, input [1:0] rd);
    begin emit({4'hF, rs, rt, rd, fn}); end
  endtask
  task eI(input [3:0] op, input [1:0] rs, input [1:0] rt, input integer imm);
    reg [7:0] i8;
    begin i8 = imm; emit({op, rs, rt, i8}); end
  endtask
  task eADD(input [1:0] rd, input [1:0] rs, input [1:0] rt); begin eR(6'd0, rs, rt, rd); end endtask
  task eSUB(input [1:0] rd, input [1:0] rs, input [1:0] rt); begin eR(6'd1, rs, rt, rd); end endtask
  task eAND(input [1:0] rd, input [1:0] rs, input [1:0] rt); begin eR(6'd2, rs, rt, rd); end endtask
  task eORR(input [1:0] rd, input [1:0] rs, input [1:0] rt); begin eR(6'd3, rs, rt, rd); end endtask
  task eNOT(input [1:0] rd, input [1:0] rs); begin eR(6'd4, rs, jnk(0), rd); end endtask
  task eTCP(input [1:0] rd, input [1:0] rs); begin eR(6'd5, rs, jnk(0), rd); end endtask
  task eSHL(input [1:0] rd, input [1:0] rs); begin eR(6'd6, rs, jnk(0), rd); end endtask
  task eSHR(input [1:0] rd, input [1:0] rs); begin eR(6'd7, rs, jnk(0), rd); end endtask
  task eJPR(input [1:0] rs, input [1:0] rd); begin eR(6'd25, rs, jnk(0), rd); end endtask
  task eJRL(input [1:0] rs, input [1:0] rd); begin eR(6'd26, rs, jnk(0), rd); end endtask
  task eWWD(input [1:0] rs); begin eR(6'd28, rs, jnk(0), jnk(0)); end endtask
  task eHLT; begin eR(6'd29, jnk(0), jnk(0), jnk(0)); end endtask
  task eENI(input [1:0] rd); begin eR(6'd30, jnk(0), jnk(0), rd); end endtask
  task eDSI(input [1:0] rd); begin eR(6'd31, jnk(0), jnk(0), rd); end endtask
  task eADI(input [1:0] rt, input [1:0] rs, input integer imm); begin eI(4'd4, rs, rt, imm); end endtask
  task eORI(input [1:0] rt, input [1:0] rs, input integer imm); begin eI(4'd5, rs, rt, imm); end endtask
  task eLHI(input [1:0] rt, input integer imm); begin eI(4'd6, jnk(0), rt, imm); end endtask
  task eLWD(input [1:0] rt, input [1:0] rs, input integer imm); begin eI(4'd7, rs, rt, imm); end endtask
  task eSWD(input [1:0] rt, input [1:0] rs, input integer imm); begin eI(4'd8, rs, rt, imm); end endtask
  task eBNE(input [1:0] rs, input [1:0] rt, input integer off); begin eI(4'd0, rs, rt, off); end endtask
  task eBEQ(input [1:0] rs, input [1:0] rt, input integer off); begin eI(4'd1, rs, rt, off); end endtask
  task eBGZ(input [1:0] rs, input integer off); begin eI(4'd2, rs, jnk(0), off); end endtask
  task eBLZ(input [1:0] rs, input integer off); begin eI(4'd3, rs, jnk(0), off); end endtask
  task eJMP(input integer t); reg [11:0] t12; begin t12 = t; emit({4'd9, t12}); end endtask
  task eJAL(input integer t); reg [11:0] t12; begin t12 = t; emit({4'd10, t12}); end endtask
  // R[r] = v (2 instructions, any 16-bit value): LHI + ADI with sign-extended low byte
  task eCONST(input [1:0] r, input [15:0] v);
    reg [7:0] hi, lo;
    begin
      hi = v[15:8] + (v[7] ? 8'd1 : 8'd0);
      lo = v[7:0];
      if (hi[5:0] == 6'd28) begin eLHI(r, hi >> 1); eSHL(r, r); end    // hi is even here
      else eLHI(r, hi);
      if (lo[5:0] == 6'd28) begin eADI(r, r, lo - 8'd1); eADI(r, r, 1); end
      else eADI(r, r, lo);
    end
  endtask

  // ------------------------------------------------------------------------------------------------------------
  // value tables
  // ------------------------------------------------------------------------------------------------------------
  function [15:0] vtab(input integer i);       // 12 interesting 16 bit values
    case (i)
      0: vtab = 16'h0000;  1: vtab = 16'h0001;  2: vtab = 16'h7FFF;  3: vtab = 16'h8000;
      4: vtab = 16'hFFFF;  5: vtab = 16'h00FF;  6: vtab = 16'hFF00;  7: vtab = 16'h1234;
      8: vtab = 16'hA5C3;  9: vtab = 16'h5A3C; 10: vtab = 16'h0080; default: vtab = 16'hFFFE;
    endcase
  endfunction
  function [7:0] itab(input integer i);        // 10 immediates
    case (i)
      0: itab = 8'h00; 1: itab = 8'h01; 2: itab = 8'h7F; 3: itab = 8'h80; 4: itab = 8'hFF;
      5: itab = 8'hFE; 6: itab = 8'h55; 7: itab = 8'hAA; 8: itab = 8'h40; default: itab = 8'hC0;
    endcase
  endfunction

  // ------------------------------------------------------------------------------------------------------------
  // directed programs (all end with HLT, which the reference reports through dbg_halt)
  // ------------------------------------------------------------------------------------------------------------
  task prog_basic;
    begin
      prog_begin;
      eWWD(0); eWWD(1); eWWD(2); eWWD(3);
      eADI(1, 0, 5);  eWWD(1);
      eADI(2, 1, -2); eWWD(2);
      eADD(3, 1, 2);  eWWD(3);
      eSUB(0, 1, 2);  eWWD(0);
      eSUB(0, 2, 1);  eWWD(0);
      eLHI(1, 8'h12); eWWD(1);
      eORI(1, 1, 8'h34); eWWD(1);
      eORI(2, 1, 8'h80); eWWD(2);
      eCONST(0, 16'h4000);
      eSWD(1, 0, 0);
      eSWD(2, 0, 3);
      eLWD(3, 0, 0); eWWD(3);
      eLWD(3, 0, 3); eWWD(3);
      eLWD(3, 0, 1); eWWD(3);
      eBEQ(1, 1, 3); eWWD(1); eWWD(2);
      eBNE(1, 1, 3); eWWD(0); eWWD(2);
      eJMP(pp + 2);  eWWD(1); eWWD(2);
      eJAL(pp + 2);  eWWD(1); eWWD(3);
      eHLT;
    end
  endtask

  task prog_hlt0;  begin prog_begin; eHLT; end endtask
  task prog_hlt1;  begin prog_begin; eWWD(0); eHLT; eWWD(1); end endtask
  task prog_hlt2;  begin prog_begin; eADI(1, 0, 9); eSWD(1, 0, 1); eLWD(2, 0, 1); eWWD(2); eHLT; end endtask
  task prog_hlt3;  begin prog_begin; eLWD(1, 0, 2); eHLT; end endtask

  task prog_imm;
    integer i, j;
    begin
      prog_begin;
      for (i = 0; i < 12; i = i + 1) begin
        eCONST(1, vtab(i));
        for (j = 0; j < 10; j = j + 1) begin
          eADI(2, 1, {24'h0, itab(j)}); eWWD(2);
          eORI(3, 1, {24'h0, itab(j)}); eWWD(3);
          eLHI(0, {24'h0, itab(j)});    eWWD(0);
        end
      end
      eHLT;
    end
  endtask

  task prog_alu;
    integer ia, ib, fn;
    begin
      prog_begin;
      for (ia = 0; ia < 8; ia = ia + 1)
        for (ib = 0; ib < 8; ib = ib + 1) begin
          eCONST(1, vtab((ia < 5) ? ia : ia + 3));
          eCONST(2, vtab((ib < 5) ? ib : ib + 3));
          for (fn = 0; fn < 8; fn = fn + 1) begin
            eR(fn[5:0], 2'd1, 2'd2, fn[0] ? 2'd3 : 2'd0);
            eWWD(fn[0] ? 3 : 0);
          end
          eSUB(0, 2, 1); eWWD(0);
          eNOT(3, 2);    eWWD(3);
          eTCP(0, 2);    eWWD(0);
          eSHL(3, 2);    eWWD(3);
          eSHR(0, 2);    eWWD(0);
        end
      eHLT;
    end
  endtask

  // every (rs, rt, rd) / (rs, rt) register-field combination with four distinct register values
  task set_regs(input [15:0] c0, input [15:0] c1, input [15:0] c2, input [15:0] c3);
    begin eCONST(0, c0); eCONST(1, c1); eCONST(2, c2); eCONST(3, c3); end
  endtask
  task wwd_all;
    begin eWWD(0); eWWD(1); eWWD(2); eWWD(3); end
  endtask
  task prog_regs;
    integer a, b, c;
    begin
      prog_begin;
      for (a = 0; a < 4; a = a + 1) for (b = 0; b < 4; b = b + 1) for (c = 0; c < 4; c = c + 1) begin
        set_regs(16'h0123, 16'h4567, 16'h89AB, 16'hCDEF);
        eSUB(c, a, b);
        wwd_all;
      end
      for (a = 0; a < 4; a = a + 1) for (b = 0; b < 4; b = b + 1) begin
        set_regs(16'h0123, 16'h4567, 16'h89AB, 16'hCDEF);
        eADI(b, a, 8'h11); wwd_all;
        set_regs(16'h0123, 16'h4567, 16'h89AB, 16'hCDEF);
        eORI(b, a, 8'h21); wwd_all;
        set_regs(16'h0123, 16'h4567, 16'h89AB, 16'hCDEF);
        eLHI(b, 8'h5D); wwd_all;
        set_regs(16'h4000, 16'h4100, 16'h4200, 16'h4300);
        eLWD(b, a, 5); wwd_all;
        set_regs(16'h4000, 16'h4100, 16'h4200, 16'h4300);
        eSWD(b, a, 7); eLWD(b == 0 ? 1 : 0, a, 7); wwd_all;
        // equality branches: R0 == R2 (0x4000), R1, R3 different
        set_regs(16'h4000, 16'h4100, 16'h4000, 16'h4300);
        eBEQ(a, b, 3); eWWD(0); eWWD(1);
        eWWD(2);
        eBNE(a, b, 3); eWWD(0); eWWD(1);
        eWWD(2);
        // greater / less than zero: R0 = 0, R1 = 5, R2 = 0x8000, R3 = 0xFFFF
        set_regs(16'h0000, 16'h0005, 16'h8000, 16'hFFFF);
        eBGZ(a, 3); eWWD(0); eWWD(1);
        eWWD(2);
        eBLZ(a, 3); eWWD(0); eWWD(1);
        eWWD(2);
      end
      eHLT;
    end
  endtask

  task prog_mem;
    integer ib, ii, k;
    reg [15:0] bv, sv;
    begin
      prog_begin;
      for (ib = 0; ib < 8; ib = ib + 1) begin
        case (ib)
          0: bv = 16'h4000; 1: bv = 16'h7FFF; 2: bv = 16'h8000; 3: bv = 16'hFFFF;
          4: bv = 16'h0000; 5: bv = 16'h1234; 6: bv = 16'hA5A5; default: bv = 16'h0100;
        endcase
        for (ii = 0; ii < 8; ii = ii + 1) begin
          sv = prnd(0);
          eCONST(2, sv); eCONST(1, bv);
          eSWD(2, 1, {24'h0, itab(ii)});
          eLWD((ii & 1) ? 3 : 0, 1, {24'h0, itab(ii)});
          eWWD((ii & 1) ? 3 : 0);
          eLWD(3, 1, {24'h0, itab(ii)} + 1);
          eWWD(3);
        end
      end
      // base register as destination, store of the base register, byte-ish patterns, back to back accesses
      eCONST(1, 16'h5000);
      eCONST(2, 16'h0BAD);
      eSWD(2, 1, 0); eSWD(1, 1, 1); eSWD(2, 1, -1); eSWD(1, 1, 127);
      eLWD(1, 1, 1);                // R1 = 0x5000 again (loaded from MEM[0x5001])
      eWWD(1);
      eLWD(2, 1, -1); eWWD(2);
      eLWD(0, 1, 0);  eLWD(3, 1, 127); eWWD(0); eWWD(3);
      eLWD(1, 1, 0);  eWWD(1);      // R1 = 0x0BAD now
      eSWD(1, 1, 0);                // address 0x0BAD, data 0x0BAD
      eLWD(2, 1, 0);  eWWD(2);
      // store/load pairs to the very same address with different data, last store wins
      eCONST(1, 16'h6000);
      for (k = 0; k < 6; k = k + 1) begin
        eCONST(2, prnd(0));
        eSWD(2, 1, k % 2);
        eLWD(3, 1, k % 2);
        eWWD(3);
      end
      // loads from program memory and from never written locations
      eCONST(1, 16'h0000);
      eLWD(2, 1, 0); eLWD(3, 1, 1); eWWD(2); eWWD(3);
      eCONST(1, 16'h9000);
      eLWD(2, 1, 0); eLWD(3, 1, 0); eLWD(0, 1, 0); eWWD(2); eWWD(3); eWWD(0);
      eHLT;
    end
  endtask

  // branches: R1 = a, R2 = b, then a branch (rs = R1, rt = R2) with offset d; the branch skips d-1 words (d>1)
  // or goes back to a landing pad (d<0).  The next fetch address shows whether it was taken.
  task br_case(input [3:0] op, input integer d, input [15:0] a, input [15:0] b);
    integer k, p0;
    begin
      eCONST(1, a); eCONST(2, b);
      if (d >= 2) begin
        eI(op, 1, (op >= 4'd2) ? jnk(0) : 2'd2, d);
        for (k = 1; k < d; k = k + 1) eWWD(k % 3);
      end else begin
        p0 = pp;
        eJMP(p0 + 1 - d);                 // go to the branch
        eJMP(p0 + 2 - d);                 // landing pad (target of the taken branch): continue behind the branch
        for (k = p0 + 2; k < p0 + 1 - d; k = k + 1) eWWD(k % 3);
        eI(op, 1, (op >= 4'd2) ? jnk(0) : 2'd2, d);
      end
    end
  endtask
  function [31:0] eqpair(input integer i);       // {a, b}
    case (i)
      0: eqpair = {16'h0000, 16'h0000}; 1: eqpair = {16'h0005, 16'h0005}; 2: eqpair = {16'h0005, 16'h0006};
      3: eqpair = {16'h0006, 16'h0005}; 4: eqpair = {16'h8000, 16'h8000}; 5: eqpair = {16'h8000, 16'h7FFF};
      6: eqpair = {16'hFFFF, 16'h7FFF}; 7: eqpair = {16'hFFFF, 16'hFFFF}; 8: eqpair = {16'h0000, 16'h8000};
      default: eqpair = {16'h1234, 16'h1235};
    endcase
  endfunction
  function [15:0] sgn(input integer i);          // values for BGZ / BLZ
    case (i)
      0: sgn = 16'h0000; 1: sgn = 16'h0001; 2: sgn = 16'h0002; 3: sgn = 16'h7FFF; 4: sgn = 16'h8000;
      5: sgn = 16'h8001; 6: sgn = 16'hFFFF; 7: sgn = 16'h0100; default: sgn = 16'hFF00;
    endcase
  endfunction
  function integer dsel(input integer i);        // small offsets
    case (i)
      0: dsel = 2; 1: dsel = 3; 2: dsel = -1; default: dsel = -3;
    endcase
  endfunction

  task prog_br_eq;
    integer op, c, di;
    reg [31:0] pr;
    begin
      prog_begin;
      for (op = 0; op < 2; op = op + 1)
        for (c = 0; c < 10; c = c + 1)
          for (di = 0; di < 4; di = di + 1) begin
            pr = eqpair(c);
            br_case(op[3:0], dsel(di), pr[31:16], pr[15:0]);
          end
      for (op = 0; op < 2; op = op + 1) begin
        br_case(op[3:0], 127,  16'h0007, op ? 16'h0007 : 16'h0008);
        br_case(op[3:0], 127,  16'h0007, op ? 16'h0008 : 16'h0007);
        br_case(op[3:0], -128, 16'h0007, op ? 16'h0007 : 16'h0008);
        br_case(op[3:0], -127, 16'h0007, op ? 16'h0007 : 16'h0008);
        br_case(op[3:0], 41,   16'h8000, op ? 16'h8000 : 16'h0000);
        br_case(op[3:0], -77,  16'h8000, op ? 16'h8000 : 16'h0000);
        br_case(op[3:0], 126,  16'h0001, op ? 16'h0001 : 16'h0000);
        br_case(op[3:0], -30,  16'hFFFF, op ? 16'hFFFF : 16'hFFFE);
      end
      eHLT;
    end
  endtask
  task prog_br_sgn;
    integer op, c, di;
    begin
      prog_begin;
      for (op = 2; op < 4; op = op + 1)
        for (c = 0; c < 9; c = c + 1)
          for (di = 0; di < 4; di = di + 1)
            br_case(op[3:0], dsel(di), sgn(c), 16'h0000);
      for (op = 2; op < 4; op = op + 1) begin
        br_case(op[3:0], 127,  16'h0007, 16'h0000);
        br_case(op[3:0], -128, 16'h0007, 16'h0000);
        br_case(op[3:0], -127, 16'h7FFF, 16'h0000);
        br_case(op[3:0], 41,   16'h0001, 16'h0000);
        br_case(op[3:0], -77,  16'h0002, 16'h0000);
        br_case(op[3:0], 126,  16'h0000, 16'h0000);
        br_case(op[3:0], -30,  16'h0000, 16'h0000);
      end
      eHLT;
    end
  endtask

  // loops (backward branches taken several times) and all kinds of jumps; R0 stays 0
  task prog_jmp;
    integer a, b, c, d, e, l;
    begin
      prog_begin;
      eWWD(0);
      eJMP(pp + 3); eWWD(1); eWWD(2);
      eWWD(3);
      eJMP(pp + 1);
      eWWD(0);
      a = pp;                      // backward jump: JMP X; Y: WWD; JMP Z; X: JMP Y; Z:
      eJMP(a + 3); eWWD(1); eJMP(a + 4); eJMP(a + 1);
      eWWD(2);
      b = pp;                      // call / return with JAL and JPR
      eJAL(b + 4);                 // R3 = b+1
      eWWD(3);                     // b+1 (after the return)
      eJMP(b + 7);                 // b+2
      eWWD(0);                     // b+3 (never)
      eWWD(3);                     // b+4: function
      eADI(1, 3, 1);               // b+5
      eJPR(3, 2);                  // b+6: return, rd = dead register R2
      eWWD(1);                     // b+7
      c = pp;                      // JRL with link in another register
      eCONST(1, c + 6);            // c, c+1
      eJRL(1, 2);                  // c+2: R2 = c+3
      eWWD(2);                     // c+3
      eJMP(c + 10);                // c+4
      eWWD(0);                     // c+5 (never)
      eWWD(2);                     // c+6: target
      eJPR(2, 1);                  // c+7: return to c+3, rd = dead R1
      eWWD(0); eWWD(0);            // c+8, c+9 (never)
      eWWD(2);                     // c+10
      d = pp;                      // JRL with rd == rs
      eCONST(1, d + 5);            // d, d+1
      eJRL(1, 1);                  // d+2: R1 = d+3
      eWWD(1);                     // d+3
      eJMP(d + 7);                 // d+4
      eWWD(1);                     // d+5
      eJPR(1, 2);                  // d+6
      eWWD(1);                     // d+7
      e = pp;                      // JRL into R3 and R0, chained JAL
      eCONST(2, e + 5);            // e, e+1
      eJRL(2, 3);                  // e+2: R3 = e+3
      eWWD(3);                     // e+3
      eJMP(e + 8);                 // e+4
      eWWD(3);                     // e+5: target
      eJPR(3, 1);                  // e+6
      eWWD(0);                     // e+7 (never)
      eJAL(pp + 1);                // e+8: R3 = e+9
      eJAL(pp + 1);                // e+9: R3 = e+10
      eWWD(3);                     // e+10
      eCONST(2, pp + 5);           // R2 = target (3 words ahead of the JRL)
      eJRL(2, 0);                  // R0 = PC+1 (R0 written, so it is no longer zero)
      eWWD(0);
      eWWD(0);
      // countdown loops
      eADI(0, 0, 0);               // R0 = 0 again (R0 = R0 + 0 might not be zero here: use SUB)
      eSUB(0, 0, 0);               // R0 = 0
      eADI(1, 0, 3);
      l = pp; eADI(1, 1, -1); eWWD(1); eBGZ(1, -2);
      eADI(2, 0, 4);
      l = pp; eADI(2, 2, -1); eWWD(2); eBNE(2, 0, -2);
      eADI(1, 0, 3);
      l = pp; eADI(1, 1, -1); eWWD(1); eSUB(3, 1, 0); eBGZ(3, -3);   // BGZ on a computed value
      eHLT;
    end
  endtask

  // page / wrap tests: JMP/JAL keep PC[15:12], branches cross pages, PC wraps around 0xFFFF -> 0x0000.  R0 stays 0.
  task prog_pages;
    integer i;
    begin
      prog_begin;
      org(16'h0000);
      eBNE(3, 0, 16);                    // 0000: second pass (R3 != 0) -> 0x0010
      eCONST(1, 16'h0FF6);               // 0001, 0002
      eJPR(1, 2);                        // 0003 -> 0x0FF6   (rd = dead R2)
      org(16'h0010);
      eWWD(3);
      eHLT;
      org(16'h0FF0);                     // landing pad of the backward cross-page branch
      eWWD(1);                           // 0FF0
      eCONST(1, 16'h1010);               // 0FF1, 0FF2
      eJPR(1, 2);                        // 0FF3 -> 0x1010
      eWWD(1);                           // 0FF4 (never)
      eWWD(1);                           // 0FF5 (never)
      eWWD(1);                           // 0FF6 entry
      eADI(2, 0, 0);                     // 0FF7 R2 = 0
      eWWD(2);                           // 0FF8
      for (i = 0; i < 5; i = i + 1) eWWD(1);   // 0FF9 .. 0FFD
      eBEQ(0, 2, 5);                     // 0FFE: taken -> 0x1003 (PC + 5, crosses the page)
      eWWD(2);                           // 0FFF (never)
      eWWD(2);                           // 1000 (never)
      eWWD(2);                           // 1001 (never)
      eWWD(2);                           // 1002 (never)
      eWWD(1);                           // 1003
      eADI(2, 0, 1);                     // 1004: R2 = 1
      eBNE(0, 2, -21);                   // 1005: taken -> 0x0FF0 (back across the page boundary)
      eWWD(3);                           // 1006 (never)
      org(16'h1010);
      eWWD(1);                           // 1010
      eCONST(1, 16'h1FF0);               // 1011, 1012
      eJPR(1, 2);                        // 1013 -> 0x1FF0
      org(16'h1FF0);
      eWWD(1);                           // 1FF0
      eADI(1, 1, 3);                     // 1FF1
      eWWD(1);                           // 1FF2
      eORR(2, 1, 1);                     // 1FF3
      eNOT(2, 2);                        // 1FF4
      eWWD(2);                           // 1FF5
      eSHL(2, 2);                        // 1FF6
      eWWD(2);                           // 1FF7
      eJMP(16'h0FFD);                    // 1FF8 -> 0x1FFD (same page)
      eWWD(1);                           // 1FF9 (never)
      eWWD(1);                           // 1FFA (never)
      eWWD(1);                           // 1FFB (never)
      eWWD(1);                           // 1FFC (never)
      eWWD(1);                           // 1FFD
      eWWD(2);                           // 1FFE
      eJMP(16'h0800);                    // 1FFF -> {1, 0x800} = 0x1800   (PC+1 would be in page 2)
      org(16'h1800);
      eWWD(1);                           // 1800
      eCONST(1, 16'h2FF0);               // 1801, 1802
      eJPR(1, 2);                        // 1803 -> 0x2FF0
      org(16'h2FF0);
      eWWD(1);                           // 2FF0
      eADD(2, 1, 1);                     // 2FF1
      eWWD(2);                           // 2FF2
      eSUB(2, 2, 1);                     // 2FF3
      eWWD(2);                           // 2FF4
      for (i = 0; i < 10; i = i + 1) eWWD(1);  // 2FF5 .. 2FFE
      eJAL(16'h0A00);                    // 2FFF -> {2, 0xA00} = 0x2A00, R3 = 0x3000
      org(16'h2A00);
      eWWD(3);                           // 2A00
      eADI(1, 3, 1);                     // 2A01
      eWWD(1);                           // 2A02
      eJPR(3, 2);                        // 2A03 -> 0x3000
      org(16'h3000);
      eWWD(3);                           // 3000
      eCONST(1, 16'hFFF4);               // 3001, 3002
      eJPR(1, 2);                        // 3003 -> 0xFFF4
      org(16'hFFF4);
      eWWD(1);                           // FFF4
      eSUB(2, 1, 3);                     // FFF5
      eWWD(2);                           // FFF6
      eADD(1, 1, 1);                     // FFF7
      eWWD(1);                           // FFF8
      for (i = 0; i < 6; i = i + 1) eWWD(3);   // FFF9 .. FFFE
      eADI(1, 0, 5);                     // FFFF -> PC wraps to 0x0000
    end
  endtask

  task prog_misc;
    integer i;
    begin
      prog_begin;
      eADI(1, 0, 3); eENI(3); eLHI(3, 8'h55); eWWD(1); eWWD(3);
      eDSI(3); eLHI(3, 8'h01); eWWD(3);
      eENI(3); eDSI(3); eENI(3); eDSI(3); eLHI(3, 8'h7F); eWWD(3);
      eADI(1, 0, 1); eADD(1, 1, 1); eADD(1, 1, 1); eADD(1, 1, 1); eWWD(1);
      eCONST(2, 16'h8000);
      for (i = 0; i < 5; i = i + 1) begin eSHR(2, 2); eWWD(2); end
      eCONST(2, 16'h4001);
      for (i = 0; i < 5; i = i + 1) begin eSHL(2, 2); eWWD(2); end
      eCONST(2, 16'h0001);
      eTCP(2, 2); eWWD(2); eTCP(2, 2); eWWD(2); eNOT(2, 2); eWWD(2); eNOT(2, 2); eWWD(2);
      eCONST(2, 16'h8000);
      eTCP(2, 2); eWWD(2);
      eCONST(0, 16'h4400); eCONST(1, 16'hCAFE);
      eSWD(1, 0, 0); eLWD(2, 0, 0); eADD(3, 2, 2); eWWD(3);
      eCONST(1, 16'h4410); eSWD(1, 0, 0);
      eCONST(2, 16'h1111); eSWD(2, 1, 0);
      eLWD(3, 0, 0); eLWD(3, 3, 0); eWWD(3);
      eLWD(2, 1, 0); eSWD(2, 1, 1); eLWD(1, 1, 1); eWWD(1);
      eWWD(0); eWWD(0); eWWD(0); eWWD(1); eWWD(2); eWWD(3);
      eAND(0, 1, 2); eWWD(0); eORR(0, 1, 2); eWWD(0); eAND(0, 0, 0); eWWD(0);
      eHLT;
    end
  endtask

  // ------------------------------------------------------------------------------------------------------------
  // random programs: only legal, fully defined instructions; forward-only control flow inside the program, a final
  // JMP restarts the body.  Memory addresses are unconstrained (the whole 64K space is backed by memory).
  // ------------------------------------------------------------------------------------------------------------
  function integer wt(input integer cfg, input integer cls);
    // classes: 0 ALU, 1 ADI, 2 ORI, 3 LHI, 4 LWD, 5 SWD, 6 branch, 7 JMP, 8 JAL, 9 JRL, 10 WWD
    case (cfg)
      0: case (cls) 0: wt = 28; 1: wt = 8;  2: wt = 5; 3: wt = 5; 4: wt = 9;  5: wt = 9;  6: wt = 14; 7: wt = 3; 8: wt = 3; 9: wt = 2; default: wt = 14; endcase
      1: case (cls) 0: wt = 40; 1: wt = 12; 2: wt = 8; 3: wt = 8; 4: wt = 0;  5: wt = 0;  6: wt = 6;  7: wt = 2; 8: wt = 0; 9: wt = 0; default: wt = 24; endcase
      2: case (cls) 0: wt = 15; 1: wt = 10; 2: wt = 3; 3: wt = 3; 4: wt = 25; 5: wt = 25; 6: wt = 5;  7: wt = 2; 8: wt = 0; 9: wt = 0; default: wt = 12; endcase
      default: case (cls) 0: wt = 15; 1: wt = 10; 2: wt = 4; 3: wt = 4; 4: wt = 3; 5: wt = 2; 6: wt = 40; 7: wt = 6; 8: wt = 6; 9: wt = 4; default: wt = 10; endcase
    endcase
  endfunction

  function [7:0] rimm(input integer dummy);
    reg [31:0] x;
    reg [7:0] v;
    begin
      x = prnd(0);
      if (x[2:0] == 3'd0) v = itab((x >> 8) % 10); else v = x[23:16];
      if (v[5:0] == 6'd28) v = v ^ 8'h01;
      rimm = v;
    end
  endfunction

  integer bstart;
  reg tmark [0:4095];           // addresses that are targets of already generated jumps / branches
  task gen_prog(input integer len, input integer cfg);
    integer endaddr, cls, tot, r, acc, k, rem, d, t, pend_ld, ld_imm;
    reg [1:0] ra, rb, rc, ld_rs;
    reg [31:0] x;
    reg [3:0] bop;
    begin
      prog_begin;
      for (k = 0; k < 4096; k = k + 1) tmark[k] = 1'b0;
      for (k = 0; k < 4; k = k + 1) begin x = prnd(0); eCONST(k, x[15:0]); end
      bstart = pp;
      endaddr = pp + len;
      pend_ld = 0;
      while (pp < endaddr) begin
        rem = endaddr - pp;
        ra = jnk(0); rb = jnk(0); rc = jnk(0);
        if (pend_ld) begin
          eLWD(rc, ld_rs, ld_imm); pend_ld = 0;
        end else begin
          tot = 0;
          for (k = 0; k < 11; k = k + 1) tot = tot + wt(cfg, k);
          r = pr_range(0, tot - 1); acc = 0; cls = -1;
          for (k = 0; k < 11; k = k + 1) begin
            acc = acc + wt(cfg, k);
            if (cls < 0 && r < acc) cls = k;
          end
          if ((cls == 6 || cls == 7 || cls == 8) && rem < 2) cls = 0;
          if (cls == 9 && (rem < 4 || tmark[pp + 1] || tmark[pp + 2])) cls = 0;   // never jump into the middle of the idiom
          case (cls)
            0: eR(pr_range(0, 7), ra, rb, rc);
            1: eADI(rb, ra, rimm(0));
            2: eORI(rb, ra, rimm(0));
            3: eLHI(rb, rimm(0));
            4: eLWD(rb, ra, rimm(0));
            5: begin
                 ld_imm = rimm(0); ld_rs = ra;
                 eSWD(rb, ra, ld_imm);
                 x = prnd(0);
                 if (x[1:0] != 2'd0) pend_ld = 1;     // read back the word just written (same base register, same offset)
               end
            6: begin
                 x = prnd(0);
                 bop = x[1:0];
                 if (bop[1] == 1'b0 && x[3:2] == 2'd0) rb = ra;      // BEQ / BNE with rs == rt
                 d = (x[6:4] < 3'd5) ? pr_range(2, 6) : pr_range(2, 40);
                 if (d > rem) d = rem;
                 tmark[pp + d] = 1'b1;
                 eI(bop, ra, rb, d);
               end
            7: begin t = pr_range(pp + 1, endaddr); tmark[t] = 1'b1; eJMP(t); end
            8: begin t = pr_range(pp + 1, endaddr); if (t[5:0] == 6'd28) t = (t < endaddr) ? t + 1 : t - 1; tmark[t] = 1'b1; eJAL(t); end
            9: begin
                 t = pr_range(pp + 3, endaddr);
                 tmark[t] = 1'b1;
                 eCONST(3, t);
                 eJRL(3, rc);
               end
            default: eWWD(ra);
          endcase
        end
      end
      eJMP(bstart);
    end
  endtask

  // ------------------------------------------------------------------------------------------------------------
  // run control (all waits are on the clock or on the reference model)
  // ------------------------------------------------------------------------------------------------------------
  function real aoff(input integer i);            // offsets inside the clock cycle for reset events
    aoff = 0.5 + i;                               // 0.5 .. 9.5 (never coincides with a clock edge or a sample point)
  endfunction

  task assert_reset(input real a);                // asynchronous assertion a ns after a posedge
    begin @(posedge clk); #(a) reset_n = 1'b0; end
  endtask
  task release_reset(input real r);               // asynchronous release r ns after a posedge
    begin @(posedge clk); #(r) reset_n = 1'b1; end
  endtask
  task pulse_reset(input real a, input integer hold, input real r);
    begin
      @(posedge clk); #(a) reset_n = 1'b0;
      repeat (hold) @(posedge clk);
      #(r) reset_n = 1'b1;
    end
  endtask
  task glitch_reset(input real a, input real w);  // reset low only between two clock edges
    begin
      @(posedge clk); #(a) reset_n = 1'b0;
      #(w) reset_n = 1'b1;
    end
  endtask

  task wait_halt(input integer maxcyc);
    integer n;
    begin
      n = 0;
      while (!ref_i.dbg_halt && n < maxcyc) begin @(posedge clk); #3; n = n + 1; end
      if (n >= maxcyc) begin
        tb_prob = tb_prob + 1; errors = errors + 1;
        $display("TBPROBLEM program did not halt");
      end
      repeat (6) @(posedge clk);
    end
  endtask

  // reset is low on entry (and was low over >= 2 edges); it is low again on exit
  task run_prog(input integer fm, input integer dm, input integer maxcyc, input integer ri, input integer ai);
    begin
      fmode = fm; dmode = dm;
      release_reset(aoff(ri));
      wait_halt(maxcyc);
      assert_reset(aoff(ai));
      repeat (2) @(posedge clk);
    end
  endtask
  task run_std(input integer maxcyc, input integer ncfg);
    integer k, fm, dm;
    begin
      for (k = 0; k < ncfg; k = k + 1) begin
        case (k)
          0: begin fm = 0; dm = 0; end
          1: begin fm = 1; dm = 1; end
          2: begin fm = 4; dm = 4; end
          3: begin fm = 0; dm = 3; end
          4: begin fm = 3; dm = 0; end
          5: begin fm = 5; dm = 6; end
          6: begin fm = 2; dm = 2; end
          7: begin fm = 7; dm = 8; end
          default: begin fm = 4; dm = 5; end
        endcase
        run_prog(fm, dm, maxcyc, (k * 3 + 1) % 10, (k * 7 + 4) % 10);
      end
    end
  endtask

  // run a (non halting) program for 'total' cycles, interleaved with 'nres' random asynchronous resets
  task run_random(input integer fm, input integer dm, input integer total, input integer nres);
    integer i, seg, style, hold;
    begin
      fmode = fm; dmode = dm;
      release_reset(aoff(rr_range(0, 9)));
      for (i = 0; i < nres; i = i + 1) begin
        seg = (rr_range(0, 3) == 0) ? rr_range(1, 6) : rr_range(5, 300);
        repeat (seg) @(posedge clk);
        if (rr_range(0, 2) == 0) begin fmode = rr_range(0, 8); dmode = rr_range(0, 8); end     // latency mode changes in the middle of a run
        style = rr_range(0, 5);
        if (style < 3)       pulse_reset(aoff(rr_range(0, 9)), rr_range(1, 3), aoff(rr_range(0, 9)));
        else if (style < 5)  glitch_reset(aoff(rr_range(0, 7)), 2.2);
        else                 pulse_reset(aoff(rr_range(0, 9)), 1, aoff(rr_range(0, 9)));
        if (rr_range(0, 2) == 0) begin fmode = rr_range(0, 8); dmode = rr_range(0, 8); end
      end
      repeat (total) @(posedge clk);
      assert_reset(aoff(rr_range(0, 9)));
      repeat (2) @(posedge clk);
    end
  endtask

  // reset in the middle of a given activity of the reference model, then continue (precondition: reset is high)
  //   kind 0: WWD execute cycle        1: memory-access window     2: fetch cycle in which the memory is ready
  //   kind 3: exec cycle of LWD/SWD    4: exec cycle of a non-memory instruction
  function cond_hit(input integer kind);
    case (kind)
      0: cond_hit = (op_r !== 16'bz);
      1: cond_hit = ref_i.dbg_mem;
      2: cond_hit = ref_i.dbg_fetch & inputReady;
      3: cond_hit = ref_i.dbg_exec_mem;
      default: cond_hit = ref_i.dbg_commit & ~ref_i.dbg_mem & ~ref_i.dbg_halt;
    endcase
  endfunction
  task reset_in_cycle(input integer kind, input real delta, input integer hold, input integer ri);
    integer n;
    begin
      n = 0;
      @(posedge clk); #3;
      while (!cond_hit(kind) && n < 3000) begin @(posedge clk); #3; n = n + 1; end
      #(delta) reset_n = 1'b0;               // still inside the same cycle (delta <= 6.5)
      repeat (hold) @(posedge clk);
      #(aoff(ri)) reset_n = 1'b1;
    end
  endtask

  // ------------------------------------------------------------------------------------------------------------
  // main stimulus
  // ------------------------------------------------------------------------------------------------------------
  integer mi, mk;
  initial begin
    for (mi = 0; mi < 65536; mi = mi + 1) begin
      mem_r[mi] = hash16(mi[15:0]); mem_d[mi] = mem_r[mi]; prot[mi] = 1'b0;
    end
    reset_n = 1'b1; inputReady = 1'b0; drv_en = 1'b0; drv_val_r = 16'h0; drv_val_d = 16'h0;
    #2 reset_n = 1'b0;                 // first (asynchronous) reset: all state becomes defined
    @(posedge clk); #1 chk_en = 1'b1;
    repeat (2) @(posedge clk);

    // ---- directed programs
    prog_basic;   run_std(600, 9);
    prog_hlt0;    run_std(100, 4);
    prog_hlt1;    run_std(100, 4);
    prog_hlt2;    run_std(200, 6);
    prog_hlt3;    run_std(200, 6);
    prog_imm;     run_std(6000, 4);
    prog_regs;    run_std(20000, 4);
    prog_mem;     run_std(8000, 9);
    prog_misc;    run_std(2000, 7);
    prog_jmp;     run_std(2000, 9);
    prog_pages;   run_std(1500, 7);
    prog_br_eq;   run_std(8000, 3);
    prog_br_sgn;  run_std(8000, 3);
    prog_alu;     run_std(30000, 2);

    // ---- random programs with resets sprinkled in
    for (mk = 0; mk < 44; mk = mk + 1) begin
      gen_prog(pr_range(30, 200), mk % 4);
      run_random(rr_range(0, 8), rr_range(0, 8), rr_range(1500, 3500), rr_range(2, 6));
    end

    // ---- reset hitting specific cycles (WWD execute, memory phases, capturing fetch, ...)
    prog_misc;
    fmode = 4; dmode = 4;
    release_reset(aoff(3));
    for (mk = 0; mk < 60; mk = mk + 1) begin
      repeat (rr_range(0, 4)) @(posedge clk);
      reset_in_cycle(mk % 5, 0.5 + 2.0 * ((mk / 5) % 4), 1 + (mk / 7) % 3, (mk * 3 + 1) % 10);
      if (mk % 4 == 0) begin fmode = rr_range(0, 8); dmode = rr_range(0, 8); end
    end
    assert_reset(aoff(6)); repeat (2) @(posedge clk);
    gen_prog(80, 0);
    fmode = 4; dmode = 6;
    release_reset(aoff(7));
    for (mk = 0; mk < 60; mk = mk + 1) begin
      repeat (rr_range(0, 30)) @(posedge clk);
      reset_in_cycle(mk % 5, 0.5 + 2.0 * ((mk / 5) % 4), 1 + (mk / 11) % 2, (mk * 7 + 2) % 10);
      if (mk % 4 == 0) begin fmode = rr_range(0, 8); dmode = rr_range(0, 8); end
    end
    assert_reset(aoff(2)); repeat (2) @(posedge clk);

    // ---- long run: the 16 bit instruction counter wraps around
    gen_prog(120, 1);
    run_random(0, 0, 136000, 0);

    repeat (4) @(posedge clk);
    $finish;
  end

  initial begin
    #60000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
