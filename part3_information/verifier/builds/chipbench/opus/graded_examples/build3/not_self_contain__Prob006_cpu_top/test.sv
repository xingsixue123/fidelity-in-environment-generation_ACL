`timescale 1 ps/1 ps
`default_nettype wire

// Testbench for the multi-cycle 16-bit CPU (TopModule vs RefModule).
//
// * Each CPU has its own memory model on its own inout data bus.  A request is
//   readM==1 (read) or, with readM==0, the CPU driving the data bus (write; there is no
//   write-enable port).  The memory answers with inputReady=1 (+ read data) after a
//   per-transaction delay of 0..8 cycles: inputReady/data are driven at a negedge and
//   withdrawn 1 time unit after the following posedge (where the CPU samples them).
// * The k-th transactions of both CPUs are answered at the same negedge (barrier),
//   so both CPUs stay cycle-aligned; the sequence of transactions (type, address,
//   read data / write data) of TopModule must equal the RefModule's.
// * Outputs are compared 1 time unit before every clock edge (race free).
//   readM/address/num_inst/data-bus are not compared inside a "memory-instruction window"
//   (from the edge that captures an LWD/SWD until both CPUs present the next fetch),
//   because the prompt does not pin down the cycle timing of memory instructions.
//   output_port is compared everywhere (16'bz outside the WWD execute cycle).
module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_readM = 0, errortime_readM = 0;
    int errors_address = 0, errortime_address = 0;
    int errors_num_inst = 0, errortime_num_inst = 0;
    int errors_output_port = 0, errortime_output_port = 0;
    int errors_data = 0, errortime_data = 0;
    int errors_mem = 0, errortime_mem = 0;
    int dbg_prints = 0;

    localparam int BAR_TMO  = 40;   // max negedges a request waits for the other CPU
    localparam int FLEX_TMO = 60;   // max length (cycles) of a memory-instruction window

    reg clk = 0;
    initial forever #5 clk = ~clk;  // posedges at 5,15,25,... negedges at 10,20,...

    reg         reset_n;
    reg         irq [0:1];          // inputReady to ref (0) / dut (1)
    reg  [15:0] drv [0:1];          // memory read data
    reg         den [0:1];          // memory drives the bus

    wire [15:0] data_ref, data_dut;
    assign data_ref = den[0] ? drv[0] : 16'hzzzz;
    assign data_dut = den[1] ? drv[1] : 16'hzzzz;

    wire        readM_ref, readM_dut;
    wire [15:0] address_ref, address_dut;
    wire [15:0] num_inst_ref, num_inst_dut;
    wire [15:0] output_port_ref, output_port_dut;
    wire        inputReady_ref = irq[0];
    wire        inputReady_dut = irq[1];

    RefModule good1 (
        .readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(inputReady_ref),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref));

    TopModule top_module1 (
        .readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(inputReady_dut),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut));

    // ------------------------------------------------------------------ memories
    reg [15:0] mem0 [0:65535];
    reg [15:0] mem1 [0:65535];

    // ------------------------------------------------------------------ PRNG (deterministic)
    int unsigned rs_state = 32'h2545_F491;
    function automatic int unsigned rnd();
        rs_state = rs_state ^ (rs_state << 13);
        rs_state = rs_state ^ (rs_state >> 17);
        rs_state = rs_state ^ (rs_state << 5);
        return rs_state;
    endfunction
    function automatic int urange(input int lo, input int hi);
        return lo + int'(rnd() % (hi - lo + 1));
    endfunction

    // ------------------------------------------------------------------ delay schedule
    int dtab [0:255];
    task automatic set_delays(input int mode);
        int i, r;
        for (i = 0; i < 256; i++) begin
            r = urange(0, 99);
            case (mode)
                0: dtab[i] = 0;
                1: dtab[i] = 1;
                2: dtab[i] = (r < 40) ? 0 : (r < 65) ? 1 : (r < 80) ? 2 : (r < 90) ? 3 : urange(4, 7);
                default: dtab[i] = urange(2, 8);
            endcase
        end
    endtask

    // ------------------------------------------------------------------ memory model
    bit        started = 0;
    bit        pend [0:1];
    bit        ptyp [0:1];          // 0 read, 1 write
    int        age  [0:1];
    bit        resp [0:1];
    int        ncomp [0:1];
    int        ncmp = 0;
    bit        desync = 0;
    bit        flex = 0;
    int        fend = 0;
    int        flex_age = 0;
    bit        r_fetch = 0;
    reg [15:0] r_word;
    reg        lt0 [0:1023], lt1 [0:1023];
    reg [15:0] la0 [0:1023], la1 [0:1023];
    reg [15:0] ld0 [0:1023], ld1 [0:1023];

    function automatic logic c_rdm(input int c);
        return (c != 0) ? readM_dut : readM_ref;
    endfunction
    function automatic logic [15:0] c_adr(input int c);
        return (c != 0) ? address_dut : address_ref;
    endfunction
    function automatic logic [15:0] c_bus(input int c);
        return (c != 0) ? data_dut : data_ref;
    endfunction

    task automatic respond(input int c);
        logic [15:0] a, v;
        int k;
        bit ok;
        a  = c_adr(c);
        k  = ncomp[c] & 1023;
        ok = 1'b1;
        if (!ptyp[c]) begin
            if (c_rdm(c) !== 1'b1) begin
                ok = 1'b0;                       // request withdrawn
            end else begin
                if ((^a) === 1'bx) v = 16'hxxxx;
                else v = (c != 0) ? mem1[a] : mem0[a];
                drv[c] = v;
                den[c] = 1'b1;
            end
        end else begin
            v = c_bus(c);
            if (c_rdm(c) === 1'b1 || v === 16'hzzzz) begin
                ok = 1'b0;                       // request withdrawn
            end else if ((^a) !== 1'bx) begin
                if (c != 0) mem1[a] = v; else mem0[a] = v;
            end
        end
        if (ok) begin
            irq[c]  = 1'b1;
            resp[c] = 1'b1;
            if (c != 0) begin lt1[k] = ptyp[c]; la1[k] = a; ld1[k] = v; end
            else begin
                lt0[k] = ptyp[c]; la0[k] = a; ld0[k] = v;
                r_fetch = (good1.state === 2'd0);
                r_word  = v;
            end
        end else begin
            pend[c] = 1'b0;
        end
    endtask

    // requests are detected / answered at negedges
    always @(negedge clk) begin
        int c, o, k, d;
        bit go;
        if (started && reset_n === 1'b1) begin
            for (c = 0; c < 2; c++) begin
                if (!pend[c]) begin
                    if (c_rdm(c) === 1'b1) begin
                        pend[c] = 1'b1; ptyp[c] = 1'b0; age[c] = 0;
                    end else if (c_bus(c) !== 16'hzzzz) begin
                        pend[c] = 1'b1; ptyp[c] = 1'b1; age[c] = 0;
                    end
                end else begin
                    age[c] = age[c] + 1;
                end
            end
            for (c = 0; c < 2; c++) begin
                if (pend[c] && !resp[c]) begin
                    o  = 1 - c;
                    k  = ncomp[c];
                    d  = dtab[k & 255];
                    if (ncomp[o] > k || desync) go = (age[c] >= d);
                    else if (ncomp[o] == k && pend[o]) go = (age[c] >= d) && (age[o] >= d);
                    else begin
                        go = (age[c] >= BAR_TMO);
                        if (go) begin
                            desync = 1'b1;       // CPUs out of step: stop waiting for each other
                            if (errors_mem == 0) errortime_mem = $time;
                            errors_mem++;
                            if (errors == 0) errortime = $time;
                            errors++;
                            if (dbg_prints < 12) begin
                                dbg_prints++;
                                $display("Mismatch at %0t: %s issued memory request #%0d but the other CPU did not",
                                         $time, (c != 0) ? "TopModule" : "RefModule", k);
                            end
                        end
                    end
                    if (go) respond(c);
                end
            end
        end
    end

    // transactions complete at the posedge where inputReady was seen
    always @(posedge clk) begin
        int c, k;
        #1;
        if (started && reset_n === 1'b1) begin
            for (c = 0; c < 2; c++) begin
                if (resp[c]) begin
                    irq[c]   = 1'b0;
                    den[c]   = 1'b0;
                    resp[c]  = 1'b0;
                    pend[c]  = 1'b0;
                    ncomp[c] = ncomp[c] + 1;
                    if (c == 0 && r_fetch) begin
                        if (r_word[15:12] == 4'd7 || r_word[15:12] == 4'd8) begin
                            flex     = 1'b1;
                            fend     = ncomp[0] + 1;
                            flex_age = 0;
                        end
                        if ((r_word[15:12] >= 4'd11 && r_word[15:12] <= 4'd14) ||
                            (r_word[15:12] == 4'd15 && r_word[5:0] > 6'd7 && r_word[5:0] != 6'd25 &&
                             r_word[5:0] != 6'd26 && r_word[5:0] != 6'd28 && r_word[5:0] != 6'd29))
                            $display("TB WARNING: unspecified instruction %h fetched at %0t", r_word, $time);
                    end
                end
            end
            while (ncmp < ncomp[0] && ncmp < ncomp[1]) begin
                k = ncmp & 1023;
                samples++;
                if (lt0[k] !== lt1[k] || la0[k] !== la1[k] || ld0[k] !== ld1[k]) begin
                    if (errors_mem == 0) errortime_mem = $time;
                    errors_mem++;
                    if (errors == 0) errortime = $time;
                    errors++;
                    if (dbg_prints < 12) begin
                        dbg_prints++;
                        $display("Mismatch at %0t: memory transaction #%0d ref=%s addr=%h data=%h  dut=%s addr=%h data=%h",
                                 $time, ncmp, lt0[k] ? "WRITE" : "READ", la0[k], ld0[k],
                                 lt1[k] ? "WRITE" : "READ", la1[k], ld1[k]);
                    end
                end
                ncmp++;
            end
            if (flex) flex_age++;
        end
    end

    always @(negedge reset_n) begin
        started  = 1'b1;
        irq[0]   = 1'b0; irq[1]   = 1'b0;
        den[0]   = 1'b0; den[1]   = 1'b0;
        pend[0]  = 1'b0; pend[1]  = 1'b0;
        resp[0]  = 1'b0; resp[1]  = 1'b0;
        ncomp[0] = 0;    ncomp[1] = 0;
        age[0]   = 0;    age[1]   = 0;
        ncmp     = 0;
        flex     = 1'b0;
    end

    // ------------------------------------------------------------------ output comparison
    // X in the reference = don't care; Z in the reference must be Z in the DUT.
    function automatic bit mism16(input logic [15:0] r, input logic [15:0] d);
        bit m;
        m = 1'b0;
        for (int i = 0; i < 16; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) m = 1'b1;
        return m;
    endfunction
    function automatic bit mism1(input logic r, input logic d);
        return (r !== 1'bx) && (r !== d);
    endfunction

    task automatic dbg(input string what, input logic [15:0] r, input logic [15:0] d);
        if (dbg_prints < 12) begin
            dbg_prints++;
            $display("Mismatch at %0t: %s ref=%h dut=%h", $time, what, r, d);
        end
    endtask

    task automatic do_sample();
        bit e, ed;
        samples++;
        e  = 1'b0;
        ed = 1'b0;
        if (flex) begin
            if ((ncomp[0] >= fend && ncomp[1] >= fend && readM_ref === 1'b1 && readM_dut === 1'b1) ||
                flex_age > FLEX_TMO)
                flex = 1'b0;
        end
        if (!flex) begin
            if (mism1(readM_ref, readM_dut)) begin
                if (errors_readM == 0) errortime_readM = $time;
                errors_readM++; e = 1'b1;
                dbg("readM", {15'd0, readM_ref}, {15'd0, readM_dut});
            end
            if (mism16(address_ref, address_dut)) begin
                if (errors_address == 0) errortime_address = $time;
                errors_address++; e = 1'b1;
                dbg("address", address_ref, address_dut);
            end
            if (mism16(num_inst_ref, num_inst_dut)) begin
                if (errors_num_inst == 0) errortime_num_inst = $time;
                errors_num_inst++; e = 1'b1;
                dbg("num_inst", num_inst_ref, num_inst_dut);
            end
            if (mism16(data_ref, data_dut)) begin
                ed = 1'b1;
                dbg("data bus", data_ref, data_dut);
            end
        end
        if (mism16(output_port_ref, output_port_dut)) begin
            if (errors_output_port == 0) errortime_output_port = $time;
            errors_output_port++; e = 1'b1;
            dbg("output_port", output_port_ref, output_port_dut);
        end
        if (started && den[1] && data_dut !== drv[1]) begin   // DUT drives the bus during a read response
            ed = 1'b1;
            dbg("data bus (contention)", drv[1], data_dut);
        end
        if (ed) begin
            if (errors_data == 0) errortime_data = $time;
            errors_data++; e = 1'b1;
        end
        if (e) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    initial begin
        #4;                       // 1 time unit before every clock edge: 4, 9, 14, ...
        forever begin
            do_sample();
            #5;
        end
    end

    // ------------------------------------------------------------------ program assembly
    int ap;
    int lab    [0:127];
    int fx_at  [0:255];
    int fx_lab [0:255];
    bit fx_jmp [0:255];
    int nfx = 0;

    localparam int R0 = 0, R1 = 1, R2 = 2, R3 = 3;
    localparam int F_ADD = 0, F_SUB = 1, F_AND = 2, F_ORR = 3, F_NOT = 4, F_TCP = 5, F_SHL = 6, F_SHR = 7;
    localparam int O_BNE = 0, O_BEQ = 1, O_BGZ = 2, O_BLZ = 3;

    task automatic put(input int a, input logic [15:0] w);
        mem0[a & 16'hFFFF] = w;
        mem1[a & 16'hFFFF] = w;
    endtask

    task automatic fill_background();
        int a;
        for (a = 0; a < 65536; a++) put(a, rnd());
    endtask

    task automatic org(input int a); ap = a; endtask
    task automatic emit(input logic [15:0] w); put(ap, w); ap = ap + 1; endtask
    task automatic lbl(input int l); lab[l] = ap; endtask

    task automatic rr(input int fn, input int s, input int t, input int d);
        emit({4'hF, s[1:0], t[1:0], d[1:0], fn[5:0]});
    endtask
    task automatic ii(input int op, input int s, input int t, input int imm);
        if (op >= 4 && op <= 7 && imm[5:0] == 6'd28) $display("TB ASM WARNING: imm[5:0]==28 at %h", ap);
        emit({op[3:0], s[1:0], t[1:0], imm[7:0]});
    endtask
    task automatic i_alu(input int fn, input int d, input int s, input int t); rr(fn, s, t, d); endtask
    task automatic i_wwd(input int s);          rr(28, s, 0, 0);  endtask
    task automatic i_jpr(input int s);          rr(25, s, 0, 0);  endtask
    task automatic i_jrl(input int d, input int s); rr(26, s, 0, d); endtask
    task automatic i_hlt();                     rr(29, 0, 0, 0);  endtask
    task automatic i_adi(input int t, input int s, input int imm); ii(4, s, t, imm); endtask
    task automatic i_ori(input int t, input int s, input int imm); ii(5, s, t, imm); endtask
    task automatic i_lhi(input int t, input int imm);              ii(6, 0, t, imm); endtask
    task automatic i_lwd(input int t, input int s, input int imm); ii(7, s, t, imm); endtask
    task automatic i_swd(input int t, input int s, input int imm); ii(8, s, t, imm); endtask
    task automatic i_br(input int op, input int s, input int t, input int l);
        fx_at[nfx] = ap; fx_lab[nfx] = l; fx_jmp[nfx] = 1'b0; nfx++;
        emit({op[3:0], s[1:0], t[1:0], 8'h00});
    endtask
    task automatic i_jmp(input int l);
        fx_at[nfx] = ap; fx_lab[nfx] = l; fx_jmp[nfx] = 1'b1; nfx++;
        emit({4'd9, 12'h000});
    endtask
    task automatic i_jmpa(input int tgt); emit({4'd9, tgt[11:0]});  endtask
    task automatic i_jala(input int tgt);
        if (tgt[5:0] == 6'd28) $display("TB ASM WARNING: JAL target[5:0]==28 at %h", ap);
        emit({4'd10, tgt[11:0]});
    endtask

    task automatic resolve();
        int i, a, t, off;
        logic [15:0] w;
        for (i = 0; i < nfx; i++) begin
            a = fx_at[i];
            t = lab[fx_lab[i]];
            w = mem0[a];
            if (fx_jmp[i]) begin
                if (t[15:12] != a[15:12]) $display("TB ASM ERROR: jump out of page at %h", a);
                w[11:0] = t[11:0];
            end else begin
                off = t - a;
                if (off < -128 || off > 127 || off == 0) $display("TB ASM ERROR: branch offset %0d at %h", off, a);
                w[7:0] = off[7:0];
            end
            put(a, w);
        end
        nfx = 0;
    endtask

    // ------------------------------------------------------------------ directed program
    // 0x0000        : JMP 0x080 (0x001..0x07F is data, reached only by a wrapping address)
    // 0x0080..      : immediates, all R-type ALU ops, branches (taken / not taken, +/- offsets,
    //                 +127/-128), loops, JMP fwd/back, JAL+JPR, JRL (incl. rd==rs), then JPR 0x5000
    // 0x0510..0x0560: subroutines / backward-jump stub
    // 0x5000..      : page-5 code: JMP / JAL keep PC[15:12]; JPR back to 0x0400
    // 0x0400 / 0x600: LWD / SWD tests (back-to-back, load-use, +/- offsets, wrap, loops), HLT
    task automatic load_directed();
        int i;
        nfx = 0;
        // preloaded data
        put(16'h4010, 16'hBEEF);
        put(16'h4011, 16'h8001);
        put(16'h4012, 16'h0600);
        put(16'h4200, 16'h0011);
        put(16'h4201, 16'h0220);
        put(16'h4202, 16'h3300);
        put(16'h4203, 16'h4004);

        org(16'h0000);
        i_jmpa(12'h080);

        org(16'h0080);
        // --- immediates
        i_lhi(R1, 8'h12);
        i_ori(R1, R1, 8'h34);           // 1234
        i_wwd(R1);
        i_adi(R2, R0, 8'hFF);           // FFFF
        i_wwd(R2);
        i_lhi(R3, 8'h80);
        i_adi(R3, R3, 8'h7F);           // 807F
        i_wwd(R3);
        i_ori(R0, R0, 8'h85);           // FF85 (sign-extended immediate)
        i_wwd(R0);
        i_adi(R0, R0, 8'h7B);           // 0000 (wrap)
        i_wwd(R0);
        i_lhi(R0, 8'hFF);
        i_adi(R0, R0, 8'h80);           // FE80
        i_wwd(R0);
        // --- R-type ALU
        i_alu(F_ADD, R0, R1, R3); i_wwd(R0);
        i_alu(F_ADD, R0, R2, R2); i_wwd(R0);
        i_alu(F_SUB, R0, R1, R3); i_wwd(R0);
        i_alu(F_SUB, R0, R3, R1); i_wwd(R0);
        i_alu(F_AND, R0, R1, R3); i_wwd(R0);
        i_alu(F_ORR, R0, R1, R3); i_wwd(R0);
        i_alu(F_NOT, R0, R1, R2); i_wwd(R0);
        i_alu(F_TCP, R0, R1, R3); i_wwd(R0);
        i_alu(F_TCP, R0, R3, R1); i_wwd(R0);
        i_alu(F_SHL, R0, R3, R2); i_wwd(R0);
        i_alu(F_SHR, R0, R3, R1); i_wwd(R0);
        i_alu(F_SHR, R0, R1, R1); i_wwd(R0);
        i_alu(F_SHL, R2, R1, R0); i_wwd(R2);
        i_alu(F_ADD, R1, R1, R1); i_wwd(R1);
        i_alu(F_SUB, R2, R2, R2); i_wwd(R2);
        i_alu(F_NOT, R2, R2, R3); i_wwd(R2);
        i_alu(F_SHR, R3, R2, R0); i_wwd(R3);
        i_alu(F_TCP, R3, R3, R0); i_wwd(R3);
        i_alu(F_AND, R3, R3, R2); i_wwd(R3);
        i_alu(F_ORR, R0, R3, R1); i_wwd(R0);
        i_lhi(R1, 8'h80);
        i_adi(R1, R1, 8'hFF);           // 7FFF
        i_alu(F_ADD, R0, R1, R3); i_wwd(R0);   // 8000 overflow
        i_alu(F_SUB, R0, R3, R1); i_wwd(R0);   // 8002
        i_alu(F_SHL, R0, R1, R1); i_wwd(R0);   // FFFE
        i_alu(F_SHR, R1, R1, R1); i_wwd(R1);   // 3FFF
        // --- branches
        i_lhi(R0, 8'h00);                  // 0
        i_adi(R1, R0, 8'h05);              // 5
        i_adi(R2, R0, 8'hFD);              // FFFD
        i_adi(R3, R0, 8'h05);              // 5
        i_br(O_BNE, R1, R3, 1);            // not taken (equal)
        i_wwd(R1);
        lbl(1);
        i_br(O_BNE, R1, R2, 2);            // taken
        i_wwd(R2);
        i_wwd(R2);
        lbl(2);
        i_br(O_BEQ, R1, R2, 3);            // not taken
        i_wwd(R3);
        lbl(3);
        i_br(O_BEQ, R1, R3, 4);            // taken
        i_adi(R1, R1, 8'h01);
        lbl(4);
        i_wwd(R1);
        i_br(O_BGZ, R1, R0, 5);            // taken (5 > 0)
        i_adi(R1, R1, 8'h01);
        i_wwd(R1);
        lbl(5);
        i_br(O_BGZ, R0, R0, 6);            // not taken (0)
        i_wwd(R3);
        lbl(6);
        i_br(O_BLZ, R1, R0, 7);            // not taken (5)
        i_wwd(R1);
        lbl(7);
        i_br(O_BLZ, R0, R0, 8);            // not taken (0)
        i_wwd(R0);
        lbl(8);
        // backward loops
        lbl(9);
        i_wwd(R1);
        i_adi(R1, R1, 8'hFF);
        i_br(O_BNE, R1, R0, 9);            // backward, taken 4 times
        i_wwd(R1);
        i_adi(R3, R0, 8'h03);
        lbl(10);
        i_adi(R3, R3, 8'hFF);
        i_wwd(R3);
        i_br(O_BGZ, R3, R0, 10);           // backward while r3 > 0
        i_adi(R1, R0, 8'h01);
        i_adi(R2, R0, 8'h00);
        lbl(11);
        i_adi(R2, R2, 8'h01);
        i_wwd(R2);
        i_br(O_BEQ, R2, R1, 11);           // backward, taken once
        i_br(O_BLZ, R2, R1, 11);           // backward, not taken (2)
        i_br(O_BNE, R2, R2, 11);           // backward, not taken
        // +127 / -128 branch offsets
        i_jmp(13);
        lbl(12);
        i_jmp(15);                         // reached only through the -128 branch
        lbl(13);
        i_br(O_BEQ, R0, R0, 14);           // +127
        for (i = 0; i < 126; i++) begin
            if (i % 2) i_wwd(R2); else i_adi(R2, R2, 8'h11);
        end
        lbl(14);
        i_br(O_BNE, R2, R0, 12);           // -128
        i_wwd(R0);
        lbl(15);
        i_wwd(R2);
        // jumps
        i_jmp(16);
        i_wwd(R1);
        i_adi(R1, R1, 8'h01);
        lbl(16);
        i_lhi(R0, 8'h00);
        i_jala(12'h510);                   // R3 = PC+1, target[9:8]=01
        i_wwd(R3);
        i_wwd(R0);                         // JPR must not have written its rd field (r0)
        i_wwd(R1);
        i_lhi(R1, 8'h05);
        i_ori(R1, R1, 8'h20);              // 0520
        i_jrl(R2, R1);                     // r2 = PC+1
        i_wwd(R2);
        i_wwd(R0);
        i_lhi(R1, 8'h05);
        i_ori(R1, R1, 8'h40);              // 0540
        i_jrl(R1, R1);                     // rd == rs
        i_wwd(R1);
        i_jmpa(12'h560);                   // forward JMP to a stub that jumps back
        lbl(17);
        i_wwd(R3);
        i_wwd(R0);
        i_lhi(R1, 8'h50);
        i_jpr(R1);                         // -> 0x5000

        org(16'h0510);                     // JAL target
        i_wwd(R3);
        i_adi(R1, R1, 8'h07);
        i_jpr(R3);
        org(16'h0520);                     // JRL target
        i_wwd(R2);
        i_wwd(R1);
        i_jpr(R2);
        org(16'h0540);
        i_wwd(R1);
        i_jpr(R1);
        org(16'h0560);
        i_adi(R3, R3, 8'h21);
        i_jmp(17);                         // backward JMP

        org(16'h5000);
        i_wwd(R1);
        i_jmpa(12'h010);                   // -> 0x5010 (PC[15:12] kept)
        i_wwd(R1);
        org(16'h5010);
        i_wwd(R1);
        i_lhi(R0, 8'h00);
        i_br(O_BEQ, R0, R0, 20);
        i_wwd(R1);
        lbl(20);
        i_jala(12'h040);                   // -> 0x5040, target[9:8]=00
        i_wwd(R1);
        org(16'h5040);
        i_wwd(R3);
        i_wwd(R0);
        i_lhi(R2, 8'h04);
        i_jpr(R2);                         // -> 0x0400

        org(16'h0400);
        i_lhi(R0, 8'h40);                  // base 4000
        i_lhi(R1, 8'h12);
        i_ori(R1, R1, 8'h34);              // 1234
        i_lhi(R2, 8'hAB);
        i_ori(R2, R2, 8'h4D);              // AB4D
        i_swd(R1, R0, 8'h05);              // [4005] = 1234
        i_swd(R2, R0, 8'hFD);              // [3FFD] = AB4D (negative offset)
        i_lwd(R3, R0, 8'h05);
        i_wwd(R3);
        i_lwd(R3, R0, 8'hFD);
        i_wwd(R3);
        i_lwd(R1, R0, 8'h10);              // BEEF
        i_lwd(R2, R0, 8'h11);              // 8001 (back-to-back loads)
        i_wwd(R1);
        i_wwd(R2);
        i_alu(F_ADD, R3, R1, R2);          // load-use
        i_wwd(R3);
        i_swd(R3, R0, 8'h20);
        i_swd(R1, R0, 8'h21);              // back-to-back stores
        i_lwd(R2, R0, 8'h20);
        i_wwd(R2);
        i_lwd(R0, R0, 8'h21);              // base register overwritten by the load
        i_wwd(R0);
        i_lhi(R0, 8'h40);
        i_swd(R0, R0, 8'h30);              // store the base register itself
        i_lwd(R1, R0, 8'h30);
        i_wwd(R1);
        i_lwd(R2, R0, 8'h10);
        i_br(O_BEQ, R2, R1, 21);           // not taken, right after a load
        i_wwd(R2);
        lbl(21);
        i_lwd(R3, R0, 8'h10);
        i_br(O_BEQ, R2, R3, 22);           // taken, right after a load
        i_wwd(R0);
        lbl(22);
        i_lwd(R1, R0, 8'h12);              // 0600
        i_jpr(R1);                         // jump to loaded address

        org(16'h0600);
        i_wwd(R1);
        i_lhi(R2, 8'hFF);
        i_swd(R3, R2, 8'h7F);              // [FF7F]
        i_lwd(R1, R2, 8'h7F);
        i_wwd(R1);
        i_ori(R2, R2, 8'hF0);              // FFF0
        i_swd(R2, R2, 8'h20);              // [0010] address wraps
        i_lwd(R3, R2, 8'h20);
        i_wwd(R3);
        i_lwd(R0, R2, 8'h80);              // [FF70]
        i_wwd(R0);
        i_lhi(R0, 8'h41);
        i_lwd(R1, R0, 8'h00);
        i_swd(R1, R0, 8'h01);              // store a loaded value
        i_wwd(R1);
        i_lwd(R2, R0, 8'h01);
        i_wwd(R2);
        i_adi(R3, R0, 8'h7F);              // 417F
        i_lwd(R3, R3, 8'h82);              // 417F-126 = 4101
        i_wwd(R3);
        i_swd(R3, R0, 8'h40);              // store followed by store/load to other address
        i_swd(R2, R0, 8'hC0);
        i_lwd(R1, R0, 8'h40);
        i_alu(F_SUB, R1, R1, R3);
        i_wwd(R1);                         // 0
        i_lhi(R0, 8'h42);                  // loop summing [4200..4203]
        i_adi(R1, R0, 8'h04);
        i_lhi(R1, 8'h00);
        i_adi(R1, R1, 8'h04);
        i_lhi(R2, 8'h00);
        lbl(23);
        i_lwd(R3, R0, 8'h00);
        i_alu(F_ADD, R2, R2, R3);
        i_swd(R2, R0, 8'h10);
        i_adi(R0, R0, 8'h01);
        i_adi(R1, R1, 8'hFF);
        i_br(O_BGZ, R1, R0, 23);
        i_wwd(R2);
        i_lwd(R1, R0, 8'h0F);              // [4213] = running sum
        i_wwd(R1);
        i_hlt();
        i_wwd(R1);                         // never executed
        i_wwd(R2);
        resolve();
    endtask

    // ------------------------------------------------------------------ random programs
    // Groups (only the first slot of a group is ever a control-flow target):
    //  0: R-type ALU   1: ADI/ORI/LHI   2: WWD   3: BNE/BEQ (forward)
    //  4: LHI rX,0..7F ; BGZ/BLZ rX (rX >= 0)    5: JMP/JAL (forward)
    //  6: LHI ; ADI ; JPR/JRL (forward target)   7: LHI rB ; LWD   8: LHI rB ; SWD
    // Data accesses go to 0x3F80..0x477F, code is 0x0000..n-1, last slot HLT.
    int gty [0:4095];

    function automatic int fwd_entry(input int b, input int n);
        int t, maxd;
        maxd = (urange(0, 99) < 25) ? 120 : 8;
        t = b + urange(1, maxd);
        if (t > n - 1) t = n - 1;
        while (t < n - 1 && gty[t] < 0) t++;
        return t;
    endfunction

    function automatic int imm_ok(input int lo, input int hi);   // random imm with imm[5:0] != 28
        int v;
        v = urange(lo, hi);
        while ((v & 63) == 28) v = urange(lo, hi);
        return v;
    endfunction

    task automatic gen_random(input int n);
        int a, t, sz, w, i, b, tg, hi, lo, op, tries;
        nfx = 0;
        a = 0;
        while (a < n - 1) begin
            w = urange(0, 99);
            if      (w < 26) t = 0;
            else if (w < 44) t = 1;
            else if (w < 52) t = 2;
            else if (w < 61) t = 3;
            else if (w < 67) t = 4;
            else if (w < 72) t = 5;
            else if (w < 77) t = 6;
            else if (w < 89) t = 7;
            else             t = 8;
            sz = (t == 6) ? 3 : (t == 4 || t == 7 || t == 8) ? 2 : 1;
            if (a + sz > n - 1) begin t = 0; sz = 1; end
            gty[a] = t;
            for (i = 1; i < sz; i++) gty[a + i] = -1;
            a = a + sz;
        end
        gty[n - 1] = 9;
        for (a = 0; a < n; a++) begin
            org(a);
            case (gty[a])
                0: i_alu(urange(0, 7), urange(0, 3), urange(0, 3), urange(0, 3));
                1: begin
                    op = urange(4, 6);
                    ii(op, urange(0, 3), urange(0, 3), imm_ok(0, 255));
                end
                2: rr(28, urange(0, 3), urange(0, 3), urange(0, 3));
                3: begin
                    tg = fwd_entry(a, n);
                    ii(urange(0, 1), urange(0, 3), urange(0, 3), (tg - a) & 255);
                end
                4: begin
                    b = urange(0, 3);
                    i_lhi(b, (urange(0, 3) == 0) ? 0 : imm_ok(1, 127));
                    tg = fwd_entry(a + 1, n);
                    ii(urange(2, 3), b, urange(0, 3), (tg - (a + 1)) & 255);
                end
                5: begin
                    tg = fwd_entry(a, n);
                    tries = 0;
                    while ((tg & 63) == 28 && tg < n - 1) tg = fwd_entry(a, n);
                    if (urange(0, 1) == 0 || (tg & 63) == 28) i_jmpa(tg);
                    else i_jala(tg);
                end
                6: begin
                    b  = urange(0, 3);
                    tg = fwd_entry(a + 2, n);
                    hi = (tg + 128) >> 8;
                    lo = tg - (hi << 8);
                    while ((lo & 63) == 28) begin
                        tg = (tg < n - 1) ? fwd_entry(tg, n) : tg;
                        hi = (tg + 128) >> 8;
                        lo = tg - (hi << 8);
                        if ((lo & 63) == 28 && tg >= n - 1) begin tg = 0; hi = 0; lo = 0; end
                    end
                    if (tg == 0) begin
                        // fallback (practically unreachable): plain forward JMP padded with ALU ops
                        i_alu(urange(0, 7), urange(0, 3), urange(0, 3), urange(0, 3));
                        i_alu(urange(0, 7), urange(0, 3), urange(0, 3), urange(0, 3));
                        i_jmpa(n - 1);
                    end else begin
                        i_lhi(b, hi);
                        i_adi(b, b, lo & 255);
                        if (urange(0, 1) == 0) i_jpr(b);
                        else i_jrl(urange(0, 3), b);
                    end
                end
                7: begin
                    b = urange(0, 3);
                    i_lhi(b, urange(8'h40, 8'h47));
                    i_lwd(urange(0, 3), b, imm_ok(0, 255));
                end
                8: begin
                    b = urange(0, 3);
                    i_lhi(b, urange(8'h40, 8'h47));
                    i_swd(urange(0, 3), b, urange(0, 255));
                end
                9: i_hlt();
                default: ;
            endcase
        end
    endtask

    // ------------------------------------------------------------------ sequencing helpers
    // all helpers return 1 time unit after a posedge (P+1); reset edges are placed at
    // P+2 / P+3 / N+2 / N+3, never on a clock edge or a sample point.
    task automatic run_until_halt(input int maxc);
        int n;
        n = 0;
        @(posedge clk); #1;
        while (good1.state !== 2'd3 && n < maxc) begin
            @(posedge clk); #1;
            n++;
        end
    endtask

    task automatic wait_ref(input int st, input int opc, input bit need_wait);
        int n;
        n = 0;
        @(posedge clk); #1;
        while (!(good1.state === st[1:0] && (opc < 0 || good1.ir[15:12] === opc[3:0]) &&
                 (!need_wait || !irq[0])) && n < 20000) begin
            @(posedge clk); #1;
            n++;
        end
    endtask

    task automatic pulse_reset();       // P+2 .. P+3 : async reset between two edges
        #1 reset_n = 1'b0;
        #1 reset_n = 1'b1;
    endtask

    initial begin
        int p;
        irq[0] = 1'b0; irq[1] = 1'b0;
        den[0] = 1'b0; den[1] = 1'b0;
        drv[0] = 16'h0000; drv[1] = 16'h0000;
        pend[0] = 1'b0; pend[1] = 1'b0;
        resp[0] = 1'b0; resp[1] = 1'b0;
        ncomp[0] = 0; ncomp[1] = 0;
        age[0] = 0; age[1] = 0;
        reset_n = 1'b1;                  // power-up: undefined until the first reset
        fill_background();
        load_directed();
        set_delays(2);

        // Run 1: directed program, mixed delays
        #12 reset_n = 1'b0;              // t=12 (between edges)
        repeat (3) @(posedge clk);
        #3 reset_n = 1'b1;               // released mid-phase: fetch of 0 must start at once
        run_until_halt(20000);
        repeat (12) @(posedge clk); #1;  // halted

        // Run 2: zero delays, short reset pulse between two edges
        load_directed();
        set_delays(0);
        pulse_reset();
        run_until_halt(20000);
        repeat (6) @(posedge clk); #1;

        // Run 3: one-cycle delays, reset straddling a negedge
        #1 reset_n = 1'b0;
        load_directed();
        set_delays(1);
        #5 reset_n = 1'b1;
        run_until_halt(20000);
        repeat (4) @(posedge clk); #1;

        // Run 4: long delays, asynchronous resets in the middle of instructions
        #1 reset_n = 1'b0;
        load_directed();
        set_delays(3);
        @(negedge clk);
        #3 reset_n = 1'b1;               // released just before a posedge
        wait_ref(2, 8, 1'b1);  pulse_reset();   // while an SWD waits for inputReady
        wait_ref(2, 7, 1'b1);  pulse_reset();   // while an LWD waits for inputReady
        wait_ref(0, -1, 1'b1); repeat (40) @(posedge clk); #1;
        wait_ref(0, -1, 1'b1); pulse_reset();   // while a fetch waits
        repeat (30) @(posedge clk); #1;
        wait_ref(1, -1, 1'b0); pulse_reset();   // in an execute cycle
        set_delays(2);
        run_until_halt(30000);
        repeat (20) @(posedge clk); #1;

        // Random programs
        for (p = 0; p < 6; p++) begin
            #1 reset_n = 1'b0;
            gen_random(500 + 80 * p);
            set_delays((p == 1) ? 0 : (p == 3) ? 1 : (p == 4) ? 3 : 2);
            repeat (2) @(posedge clk);
            #3 reset_n = 1'b1;
            if (p == 2) begin
                repeat (300) @(posedge clk); #1;
                pulse_reset();           // restart in the middle of the program
            end
            run_until_halt(30000);
            repeat (5) @(posedge clk); #1;
        end
        #2 $finish;
    end

    final begin
        if (errors_readM) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "readM", errors_readM, errortime_readM);
        else $display("Hint: Output '%s' has no mismatches.", "readM");
        if (errors_address) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "address", errors_address, errortime_address);
        else $display("Hint: Output '%s' has no mismatches.", "address");
        if (errors_num_inst) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "num_inst", errors_num_inst, errortime_num_inst);
        else $display("Hint: Output '%s' has no mismatches.", "num_inst");
        if (errors_output_port) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "output_port", errors_output_port, errortime_output_port);
        else $display("Hint: Output '%s' has no mismatches.", "output_port");
        if (errors_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data", errors_data, errortime_data);
        else $display("Hint: Output '%s' has no mismatches.", "data");
        if (errors_mem) $display("Hint: Memory transactions (fetch/load/store sequence) have %0d mismatches. First mismatch occurred at time %0d.", errors_mem, errortime_mem);
        else $display("Hint: Memory transactions (fetch/load/store sequence) have no mismatches.");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #20000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
