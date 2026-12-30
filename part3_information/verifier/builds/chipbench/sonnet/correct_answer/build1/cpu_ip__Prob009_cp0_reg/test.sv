`timescale 1ns/1ps
// Testbench for the CP0 register file.
// Inputs are applied at the falling clock edge.  RefModule/TopModule outputs are compared 5 times per cycle
// (+2, +8 after the rising edge, +11 after the inputs changed, +14 inside an optional input glitch, +19).
// What is (deliberately) not compared / how ambiguity is handled:
//  * Reset style is not specified: in the half cycle after rst rose (before the clock edge that samples it)
//    only data_o (must be 0 while rst is high) is compared; all registers are compared from the edge on.
//  * data_o is compared only for raddr 9,11,12,13,14,15,16 (and for any raddr while rst is high).
//  * Which bits of Cause a CAUSE write modifies is not specified.  Bits other than BD[31], IP[15:10] and
//    ExcCode[6:2] are checked by a learning model: they may only change at a CAUSE write, only to the
//    written data bit, bits that changed once must follow the written data at every later CAUSE write,
//    they are 0 after reset, and at least one bit must be writable.
//  * cause_o[15:10] (IP, registered int_i) is not compared after the inputs changed in a cycle, so a
//    combinational copy of int_i is accepted as well as the registered one.
//  * A simultaneous write to STATUS/EPC and an exception that modifies the same register is never driven
//    (the prompt gives no priority).
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;          // period 20, rising edges at 10, 30, ...

    reg         rst = 1'b1;
    reg         we_i = 1'b0;
    reg  [4:0]  waddr_i = 5'd0;
    reg  [4:0]  raddr_i = 5'd0;
    reg  [31:0] data_i = 32'd0;
    reg  [31:0] excepttype_i = 32'd0;
    reg  [5:0]  int_i = 6'd0;
    reg  [31:0] current_inst_addr_i = 32'd0;
    reg         is_in_delayslot_i = 1'b0;

    wire [31:0] r_data, r_count, r_compare, r_status, r_cause, r_epc, r_config, r_prid;
    wire        r_timer;
    wire [31:0] d_data, d_count, d_compare, d_status, d_cause, d_epc, d_config, d_prid;
    wire        d_timer;

    RefModule good1 (
        .clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(r_data), .count_o(r_count), .compare_o(r_compare), .status_o(r_status),
        .cause_o(r_cause), .epc_o(r_epc), .config_o(r_config), .prid_o(r_prid), .timer_int_o(r_timer));

    TopModule top_module1 (
        .clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(d_data), .count_o(d_count), .compare_o(d_compare), .status_o(d_status),
        .cause_o(d_cause), .epc_o(d_epc), .config_o(d_config), .prid_o(d_prid), .timer_int_o(d_timer));

    localparam [31:0] PIN = 32'h8000FC7C;    // BD, IP[7:2], ExcCode : fully specified bits of Cause
    localparam [31:0] NPM = ~PIN;
    localparam [31:0] IPM = 32'h0000FC00;

    integer errors  = 0;
    integer samples = 0;
    reg     armed = 1'b0;
    reg     rst_seen = 1'b0;           // rst as sampled by the last rising edge
    reg     e_rst, e_cw;               // edge info: reset / CAUSE write at the last rising edge
    reg [31:0] e_data;
    reg [31:0] np_last = 32'd0;        // d_cause & NPM at the previous sample
    reg        np_valid = 1'b0;
    reg [31:0] wd = 32'd0;             // learned writable bits of Cause
    integer    n_timer = 0, n_exc = 0;

    function raddr_listed;
        input [4:0] a;
        begin
            case (a)
                5'd9, 5'd11, 5'd12, 5'd13, 5'd14, 5'd15, 5'd16: raddr_listed = 1'b1;
                default: raddr_listed = 1'b0;
            endcase
        end
    endfunction

    task cmp;
        input integer idx;
        reg bad, late, skipregs;
        reg [31:0] pin, np_new, chg;
        begin
            if (armed) begin
                samples = samples + 1;
                bad = 1'b0;
                late = (idx >= 2);
                skipregs = (rst === 1'b1) && (rst_seen !== 1'b1);
                pin = PIN;
                if (late) pin = PIN & ~IPM;
                // ---- data_o
                if (rst === 1'b1) begin
                    if (d_data !== 32'd0) bad = 1'b1;
                end else if (raddr_listed(raddr_i)) begin
                    if (raddr_i == 5'd13) begin
                        if (((d_data ^ r_data) & pin) !== 32'd0) bad = 1'b1;
                        if ((d_data & NPM) !== (d_cause & NPM)) bad = 1'b1;
                    end else begin
                        if (d_data !== r_data) bad = 1'b1;
                    end
                end
                // ---- registers
                if (!skipregs) begin
                    if (d_count   !== r_count)   bad = 1'b1;
                    if (d_compare !== r_compare) bad = 1'b1;
                    if (d_status  !== r_status)  bad = 1'b1;
                    if (d_epc     !== r_epc)     bad = 1'b1;
                    if (d_config  !== r_config)  bad = 1'b1;
                    if (d_prid    !== r_prid)    bad = 1'b1;
                    if (d_timer   !== r_timer)   bad = 1'b1;
                    if (((d_cause ^ r_cause) & pin) !== 32'd0) bad = 1'b1;
                    if ((^d_cause) === 1'bx) bad = 1'b1;
                    // learning model for the unspecified writable bits of Cause (checked right after a rising edge)
                    np_new = d_cause & NPM;
                    if (idx == 0) begin
                        if (e_rst) begin
                            if (np_new !== 32'd0) bad = 1'b1;
                        end else if (np_valid) begin
                            if (e_cw) begin
                                chg = np_new ^ np_last;
                                if ((chg & (np_new ^ e_data)) !== 32'd0) bad = 1'b1;
                                wd = wd | chg;
                                if (((np_new ^ e_data) & wd) !== 32'd0) bad = 1'b1;
                            end else begin
                                if (np_new !== np_last) bad = 1'b1;
                            end
                        end
                        np_valid = 1'b1;
                    end
                    np_last = np_new;
                end
                if (bad) begin
                    errors = errors + 1;
                    if (errors <= 12)
                        $display("MISMATCH t=%0t idx=%0d rst=%b we=%b wa=%0d ra=%0d d=%h exc=%h  data(d/r)=%h/%h count=%h/%h cmp=%h/%h status=%h/%h cause=%h/%h epc=%h/%h cfg=%h/%h prid=%h/%h timer=%b/%b",
                                 $time, idx, rst, we_i, waddr_i, raddr_i, data_i, excepttype_i, d_data, r_data,
                                 d_count, r_count, d_compare, r_compare, d_status, r_status, d_cause, r_cause,
                                 d_epc, r_epc, d_config, r_config, d_prid, r_prid, d_timer, r_timer);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        if (rst === 1'b1) armed = 1'b1;
        rst_seen = rst;
        e_rst = (rst === 1'b1);
        e_cw  = (we_i === 1'b1) && (waddr_i === 5'd13) && (rst !== 1'b1);
        e_data = data_i;
        if (r_timer === 1'b1) n_timer = n_timer + 1;
        #2  cmp(0);
        #6  cmp(1);   // +8
        #3  cmp(2);   // +11
        #3  cmp(3);   // +14
        #5  cmp(4);   // +19
    end

    // ------------------------------------------------------------------ stimulus helpers
    integer seed = 32'h0C9E1234;

    function integer rn;
        input integer n;
        reg [31:0] r;
        begin
            r = $random(seed);
            rn = r % n;
        end
    endfunction

    function [31:0] rnd_data;
        input integer dummy;
        integer k;
        reg [31:0] r;
        begin
            k = rn(16);
            r = $random(seed);
            case (k)
                0: rnd_data = 32'd0;
                1: rnd_data = 32'hFFFFFFFF;
                2: rnd_data = r & 32'hFF;
                3: rnd_data = 32'd1 << r[4:0];
                4: rnd_data = ~(32'd1 << r[4:0]);
                5: rnd_data = 32'h80000000;
                6: rnd_data = 32'hFFFFFFFC;
                default: rnd_data = r;
            endcase
        end
    endfunction

    function [31:0] rnd_addr;
        input integer dummy;
        integer k;
        reg [31:0] r;
        begin
            k = rn(10);
            r = $random(seed);
            case (k)
                0: rnd_addr = 32'd0;
                1: rnd_addr = 32'd1;
                2: rnd_addr = 32'd2;
                3: rnd_addr = 32'd3;
                4: rnd_addr = 32'd4;
                5: rnd_addr = 32'hFFFFFFFC;
                6: rnd_addr = r & 32'h0000FFFF;
                default: rnd_addr = r;
            endcase
        end
    endfunction

    function exc_hits_status;
        input [31:0] e;
        begin
            case (e)
                32'h1, 32'h8, 32'ha, 32'hc, 32'hd, 32'he: exc_hits_status = 1'b1;
                default: exc_hits_status = 1'b0;
            endcase
        end
    endfunction

    function exc_hits_epc;
        input [31:0] e;
        begin
            case (e)
                32'h1: exc_hits_epc = 1'b1;
                32'h8, 32'ha, 32'hc, 32'hd: exc_hits_epc = (r_status[1] !== 1'b1);
                default: exc_hits_epc = 1'b0;
            endcase
        end
    endfunction

    // wait for the next falling edge; before that, optionally glitch an input in the middle of the cycle.
    // Afterwards put the "idle" defaults on the inputs (rst=0, we=0, no exception, random int/addr/ds).
    // A write to STATUS/EPC that would coincide with an exception that modifies the same register is removed.
    integer ra_seq = 0;
    task tick;
        input integer gl;
        reg        s_we, s_ds;
        reg [4:0]  s_wa;
        reg [31:0] s_d, s_ex, s_ca;
        begin
            if (rst !== 1'b1) begin
                if (we_i && waddr_i == 5'd12 && exc_hits_status(excepttype_i)) we_i = 1'b0;
                if (we_i && waddr_i == 5'd14 && exc_hits_epc(excepttype_i))    we_i = 1'b0;
            end
            if (gl != 0) begin
                s_we = we_i; s_wa = waddr_i; s_d = data_i; s_ex = excepttype_i; s_ca = current_inst_addr_i; s_ds = is_in_delayslot_i;
                #2;
                case (gl)
                    1: we_i = ~we_i;
                    2: excepttype_i = ~excepttype_i;
                    3: waddr_i = ~waddr_i;
                    4: data_i = ~data_i;
                    5: is_in_delayslot_i = ~is_in_delayslot_i;
                    6: current_inst_addr_i = ~current_inst_addr_i;
                    default: begin we_i = ~we_i; excepttype_i = 32'd1; waddr_i = 5'd9; data_i = ~data_i; end
                endcase
                #3;
                we_i = s_we; waddr_i = s_wa; data_i = s_d; excepttype_i = s_ex; current_inst_addr_i = s_ca; is_in_delayslot_i = s_ds;
            end
            @(negedge clk);
            rst = 1'b0; we_i = 1'b0; excepttype_i = 32'd0;
            waddr_i = rn(32);
            data_i = rnd_data(0);
            int_i = $random(seed);
            current_inst_addr_i = rnd_addr(0);
            is_in_delayslot_i = $random(seed);
            ra_seq = (ra_seq + 1) % 32;
            raddr_i = ra_seq;
        end
    endtask

    task idle;
        input integer n;
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) tick(0);
        end
    endtask

    task wr;
        input [4:0]  a;
        input [31:0] d;
        begin
            we_i = 1'b1; waddr_i = a; data_i = d;
            tick(0);
        end
    endtask

    task wr_rd;     // write and read the same register in the same cycle
        input [4:0]  a;
        input [31:0] d;
        begin
            we_i = 1'b1; waddr_i = a; data_i = d; raddr_i = a;
            tick(0);
        end
    endtask

    task exc;
        input [31:0] e;
        input [31:0] addr;
        input        ds;
        begin
            excepttype_i = e; current_inst_addr_i = addr; is_in_delayslot_i = ds;
            tick(0);
        end
    endtask

    task do_reset;
        input integer n;
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) begin
                rst = 1'b1;
                tick(0);
            end
        end
    endtask

    task read_all;     // sweep raddr 0..31
        integer i;
        begin
            for (i = 0; i < 32; i = i + 1) begin
                raddr_i = i;
                tick(0);
            end
        end
    endtask

    // ---------------------------------------------------------------- random phase
    // exc_rate/we_rate in percent; cmp_wr: allow COMPARE writes; gl_rate: 1 in gl_rate cycles has a glitch
    integer rst_burst = 0;
    task rand_cycle;
        input integer exc_rate;
        input integer we_rate;
        input integer cmp_wr;
        input integer gl_rate;
        integer k, e, g;
        reg [31:0] d;
        begin
            // reset
            if (rst_burst > 0) begin
                rst = 1'b1; rst_burst = rst_burst - 1;
            end else if (rn(250) == 0) begin
                rst = 1'b1; rst_burst = rn(3);
            end
            // exception
            k = rn(100);
            if (k >= exc_rate) excepttype_i = 32'd0;
            else begin
                e = rn(100);
                if (e < 14)      excepttype_i = 32'h1;
                else if (e < 26) excepttype_i = 32'h8;
                else if (e < 38) excepttype_i = 32'ha;
                else if (e < 50) excepttype_i = 32'hc;
                else if (e < 62) excepttype_i = 32'hd;
                else if (e < 80) excepttype_i = 32'he;
                else if (e < 92) begin
                    case (rn(16))
                        0: excepttype_i = 32'h2;        1: excepttype_i = 32'h3;
                        2: excepttype_i = 32'h4;        3: excepttype_i = 32'h5;
                        4: excepttype_i = 32'h6;        5: excepttype_i = 32'h7;
                        6: excepttype_i = 32'h9;        7: excepttype_i = 32'hb;
                        8: excepttype_i = 32'hf;        9: excepttype_i = 32'h10;
                        10: excepttype_i = 32'h101;     11: excepttype_i = 32'h108;
                        12: excepttype_i = 32'h8000000e; 13: excepttype_i = 32'h80000001;
                        14: excepttype_i = 32'h1000000d; default: excepttype_i = 32'h00010008;
                    endcase
                end else if (e < 96) excepttype_i = ($random(seed) | 32'h1);
                else excepttype_i = $random(seed);
            end
            // write
            if (rn(100) < we_rate) begin
                we_i = 1'b1;
                k = rn(100);
                if (k < 70)      begin case (rn(5)) 0: waddr_i = 5'd9; 1: waddr_i = 5'd11; 2: waddr_i = 5'd12; 3: waddr_i = 5'd13; default: waddr_i = 5'd14; endcase end
                else if (k < 82) waddr_i = (rn(2) == 0) ? 5'd15 : 5'd16;
                else             waddr_i = rn(32);
                if (waddr_i == 5'd11 && !cmp_wr) we_i = 1'b0;
                d = rnd_data(0);
                if (waddr_i == 5'd11) begin
                    k = rn(10);
                    if (k < 6)       d = r_count + 32'd1 + rn(6);
                    else if (k < 7)  d = 32'd0;
                    else if (k < 8)  d = r_count + 32'd1;
                end
                if (waddr_i == 5'd9) begin
                    k = rn(10);
                    if (k < 4 && r_compare != 32'd0) d = r_compare - rn(4);
                    else if (k < 5) d = 32'hFFFFFFFE;
                    else if (k < 6) d = 32'hFFFFFFFF;
                end
                data_i = d;
            end
            // raddr
            if (rn(10) < 7) begin
                case (rn(7)) 0: raddr_i = 5'd9; 1: raddr_i = 5'd11; 2: raddr_i = 5'd12; 3: raddr_i = 5'd13; 4: raddr_i = 5'd14; 5: raddr_i = 5'd15; default: raddr_i = 5'd16; endcase
            end
            g = 0;
            if (gl_rate != 0 && rn(gl_rate) == 0) g = 1 + rn(7);
            tick(g);
        end
    endtask

    integer i, j, ph, c;
    reg [31:0] x;

    initial begin
        @(negedge clk);
        // ---- power-up reset with garbage on the other inputs (rst has priority)
        we_i = 1'b1; waddr_i = 5'd9; data_i = 32'hFFFFFFF0; excepttype_i = 32'h8; current_inst_addr_i = 32'h1000; int_i = 6'h3F;
        rst = 1'b1; raddr_i = 5'd12; tick(0);
        we_i = 1'b1; waddr_i = 5'd12; data_i = 32'hFFFFFFFF; excepttype_i = 32'h1; rst = 1'b1; raddr_i = 5'd15; tick(0);
        rst = 1'b1; raddr_i = 5'd16; tick(0);
        // ---- after reset: read everything, count runs
        read_all;
        read_all;
        // ---- every register write, read back in the same cycle and later
        for (i = 0; i < 32; i = i + 1) begin
            wr_rd(i[4:0], 32'hA5A5A5A5 ^ i);
            idle(1);
            read_all;
        end
        for (i = 0; i < 32; i = i + 1) begin
            wr_rd(i[4:0], 32'h5A5A5A5A ^ (i << 8));
            raddr_i = i;
            tick(0);
        end
        for (i = 0; i < 32; i = i + 1) begin
            wr(i[4:0], 32'hFFFFFFFF);
            read_all;
            wr(i[4:0], 32'h00000000);
            read_all;
        end
        do_reset(2);
        read_all;
        // ---- count: write and wrap
        wr(5'd9, 32'hFFFFFFFD); idle(6);
        wr(5'd9, 32'd100);      idle(3);
        wr(5'd9, 32'd0);        idle(2);
        // ---- timer interrupt
        wr(5'd11, 32'd0); wr(5'd9, 32'd0); idle(5);            // compare = 0: never
        wr(5'd11, 32'd5);  idle(10);                           // count passes 5 : match
        wr(5'd11, 32'd0);  idle(2);                            // clears
        wr(5'd9, 32'd20);  wr(5'd11, 32'd25); idle(12);        // match then hold
        wr(5'd9, 32'd1000); idle(20);                          // still asserted
        wr(5'd11, 32'd2000); idle(4);                          // write deasserts
        wr(5'd9, 32'd1990); idle(15);                          // match at 2000
        // write COMPARE exactly when the match edge happens (write wins over set)
        wr(5'd11, 32'd0);
        wr(5'd9, 32'd77); wr(5'd11, 32'd80); idle(1);
        for (i = 0; i < 6; i = i + 1) begin
            if (r_count != r_compare) idle(1);
        end
        wr_rd(5'd11, 32'd500);                                  // count==compare right now
        idle(4);
        // same with a COUNT write at the match edge, and with a write of the same value
        wr(5'd11, 32'd0); wr(5'd9, 32'd300); wr(5'd11, 32'd304); idle(1);
        for (i = 0; i < 8; i = i + 1) if (r_count != r_compare) idle(1);
        wr(5'd9, 32'd1);  idle(3);
        wr(5'd11, 32'd0); idle(2);
        wr(5'd9, 32'd600); wr(5'd11, 32'd604); idle(1);
        for (i = 0; i < 8; i = i + 1) if (r_count != r_compare) idle(1);
        wr(5'd11, 32'd604); idle(3);
        // compare = 0xFFFFFFFF with count wrapping through it
        wr(5'd11, 32'hFFFFFFFF); wr(5'd9, 32'hFFFFFFF0); idle(24);
        wr(5'd11, 32'd1); wr(5'd9, 32'hFFFFFFFE); idle(6);   // compare=1: match one cycle after count==1
        wr(5'd9, 32'd0); wr(5'd11, 32'd0); idle(3);
        // writes to other addresses must not change anything
        wr(5'd15, 32'h12345678); wr(5'd16, 32'h87654321); wr(5'd10, 32'h11111111); wr(5'd8, 32'h22222222);
        wr(5'd0, 32'h33333333); wr(5'd31, 32'h44444444); wr(5'd17, 32'h55555555);
        read_all;

        // ---- exceptions: every type, delay slot on/off, EXL clear/set
        do_reset(1);
        for (j = 0; j < 2; j = j + 1)            // j: EXL state at the exception (0 = cleared first, 1 = set)
          for (i = 0; i < 12; i = i + 1) begin
            // clear or set EXL through the register (status write; no exception in this cycle)
            wr_rd(5'd12, j ? 32'h10000002 : 32'h10000000);
            for (c = 0; c < 4; c = c + 1) begin
                case (i)
                    0: x = 32'h1;  1: x = 32'h8;  2: x = 32'ha;  3: x = 32'hc;  4: x = 32'hd;  5: x = 32'he;
                    6: x = 32'h0;  7: x = 32'h2;  8: x = 32'h9;  9: x = 32'hb;  10: x = 32'hf; default: x = 32'h101;
                endcase
                wr(5'd14, 32'hDEAD0000 + i);
                exc(x, 32'h00400000 + 32'h10 * c + i, c[0]);
                raddr_i = 5'd12; tick(0);
                raddr_i = 5'd13; tick(0);
                raddr_i = 5'd14; tick(0);
                // second exception in a row (EXL now 1 for everything but ERET)
                exc(x, 32'h00500000 + 32'h10 * c, ~c[0]);
                read_all;
                wr_rd(5'd12, 32'h10000000);
            end
          end
        // delay-slot address underflow
        wr(5'd12, 32'h10000000);
        exc(32'h8, 32'h00000000, 1'b1); idle(1);
        wr(5'd12, 32'h10000000);
        exc(32'h1, 32'h00000002, 1'b1); idle(1);
        exc(32'h1, 32'h00000003, 1'b0); idle(1);       // interrupt updates epc/BD even with EXL=1
        exc(32'h1, 32'hFFFFFFFC, 1'b1); idle(1);
        exc(32'h8, 32'h00000100, 1'b0); idle(1);       // EXL=1: epc/BD unchanged, ExcCode changes
        exc(32'hd, 32'h00000200, 1'b1); idle(1);
        exc(32'he, 32'h00000300, 1'b1); idle(1);       // ERET clears EXL only
        exc(32'hc, 32'h00000400, 1'b1); idle(1);       // EXL=0 again: epc/BD updated
        exc(32'hd, 32'h00000500, 1'b0); idle(1);
        exc(32'he, 32'h00000600, 1'b0); idle(1);
        exc(32'he, 32'h00000700, 1'b0); idle(1);       // ERET with EXL already 0
        exc(32'ha, 32'h00000800, 1'b0); idle(1);
        // exceptions together with CAUSE writes and int_i changes
        for (i = 0; i < 8; i = i + 1) begin
            we_i = 1'b1; waddr_i = 5'd13; data_i = $random(seed); excepttype_i = (i & 1) ? 32'h8 : 32'h1;
            current_inst_addr_i = 32'h1234 + i; is_in_delayslot_i = i[1]; int_i = $random(seed); raddr_i = 5'd13;
            tick(0);
            idle(2);
            wr(5'd12, 32'h10000000);
        end
        // IP field follows int_i
        for (i = 0; i < 70; i = i + 1) begin
            int_i = i; raddr_i = 5'd13; tick(0);
        end
        // reset in the middle of everything
        wr(5'd11, 32'd10); exc(32'h8, 32'h777, 1'b1); wr(5'd14, 32'hCAFEBABE); idle(3);
        do_reset(1); read_all;
        wr(5'd11, 32'd3); idle(8);
        do_reset(3); read_all;

        // ---- random phases
        for (ph = 0; ph < 6; ph = ph + 1) begin
            for (c = 0; c < 6000; c = c + 1) begin
                case (ph)
                    0: rand_cycle(35, 55, 1, 40);
                    1: rand_cycle(8,  50, 1, 40);
                    2: rand_cycle(50, 70, 1, 0);
                    3: rand_cycle(15, 40, 0, 30);      // no COMPARE writes: long sticky timer intervals
                    4: rand_cycle(25, 60, 1, 20);
                    default: rand_cycle(3, 30, 0, 0);
                endcase
            end
        end
        // timer-focused phase: keep compare close to count so matches are frequent
        for (c = 0; c < 4000; c = c + 1) begin
            if (rn(8) == 0) begin
                we_i = 1'b1; waddr_i = 5'd11; data_i = r_count + 32'd1 + rn(3);
            end else if (rn(8) == 0) begin
                we_i = 1'b1; waddr_i = 5'd9; data_i = (r_compare != 32'd0) ? r_compare - rn(3) : 32'd5;
            end
            raddr_i = (rn(2) == 0) ? 5'd11 : 5'd9;
            tick(0);
        end
        idle(4);
        #5;
        $finish;
    end

    final begin
        if (wd === 32'd0) begin
            errors = errors + 1;
            $display("MISMATCH: no bit of cause_o ever changed on a CAUSE write");
        end
        $display("Hint: timer_int high cycles=%0d writable cause bits seen=%h", n_timer, wd);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #400000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
