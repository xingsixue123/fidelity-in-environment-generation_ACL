`timescale 1 ps/1 ps
`default_nettype wire

// Stimulus for the CP0 register block.
// cyc(...) drives the synchronous inputs (nonblocking, right after a rising edge)
// and waits for the rising edge that samples them. raddr_i and int_i are driven by
// a separate process in the middle of both clock phases (data_o is combinational).
// rst is changed mid-phase and every assertion covers at least one rising edge.
module tb_stim (
    input               clk,
    output logic        rst,
    output logic        we_i,
    output logic [4:0]  waddr_i,
    output logic [4:0]  raddr_i,
    output logic [31:0] data_i,
    output logic [31:0] excepttype_i,
    output logic [5:0]  int_i,
    output logic [31:0] current_inst_addr_i,
    output logic        is_in_delayslot_i
);
    localparam logic [4:0] A_COUNT = 5'd9, A_COMPARE = 5'd11, A_STATUS = 5'd12, A_CAUSE = 5'd13,
                           A_EPC = 5'd14, A_PRID = 5'd15, A_CONFIG = 5'd16;
    localparam logic [31:0] E_INT = 32'h1, E_SYS = 32'h8, E_RI = 32'ha, E_OV = 32'hc, E_TRAP = 32'hd,
                            E_ERET = 32'he, E_NONE = 32'h0;

    // tb-side tracking of count/compare (for aiming at timer matches)
    logic [31:0] count_m, compare_m;

    task automatic cyc(input logic we, input logic [4:0] wa, input logic [31:0] d,
                       input logic [31:0] et, input logic ds, input logic [31:0] addr);
        we_i <= we; waddr_i <= wa; data_i <= d; excepttype_i <= et;
        is_in_delayslot_i <= ds; current_inst_addr_i <= addr;
        @(posedge clk);
        if (rst) begin
            count_m = 32'd0; compare_m = 32'd0;
        end else begin
            count_m = (we && wa == A_COUNT) ? d : count_m + 32'd1;
            if (we && wa == A_COMPARE) compare_m = d;
        end
    endtask

    task automatic nop(input int n);
        repeat (n) cyc(1'b0, $urandom, $urandom, E_NONE, $urandom, $urandom);
    endtask
    task automatic wr(input logic [4:0] wa, input logic [31:0] d);
        cyc(1'b1, wa, d, E_NONE, $urandom, $urandom);
    endtask
    task automatic ex(input logic [31:0] et, input logic ds, input logic [31:0] addr);
        cyc(1'b0, $urandom, $urandom, et, ds, addr);
    endtask
    // run idle cycles until the register value count == compare (next edge matches)
    task automatic until_match();
        int g;
        g = 0;
        while (count_m != compare_m && g < 64) begin nop(1); g++; end
    endtask

    // random choices
    function automatic logic [31:0] rnd_except();
        int c;
        c = $urandom_range(0, 99);
        if (c < 60) return E_NONE;
        if (c < 81) case ($urandom_range(0, 4))
                        0: return E_INT; 1: return E_SYS; 2: return E_RI;
                        3: return E_OV;  default: return E_TRAP;
                    endcase
        if (c < 93) return E_ERET;
        case ($urandom_range(0, 9))
            0: return 32'h2;  1: return 32'h9;  2: return 32'hb;  3: return 32'hf;
            4: return 32'h10; 5: return 32'h101; 6: return 32'h0001_0008; 7: return 32'h8000_000c;
            8: return 32'h0000_002e; default: return $urandom;
        endcase
    endfunction
    function automatic logic [4:0] rnd_waddr();
        if ($urandom_range(0, 9) < 8) case ($urandom_range(0, 4))
            0: return A_COUNT; 1: return A_COMPARE; 2: return A_STATUS; 3: return A_CAUSE; default: return A_EPC;
        endcase
        return $urandom;
    endfunction
    function automatic logic [4:0] rnd_raddr();
        if ($urandom_range(0, 19) < 17) case ($urandom_range(0, 6))
            0: return A_COUNT; 1: return A_COMPARE; 2: return A_STATUS; 3: return A_CAUSE;
            4: return A_EPC;   5: return A_PRID;    default: return A_CONFIG;
        endcase
        return $urandom;
    endfunction
    function automatic logic [31:0] rnd_addr();
        case ($urandom_range(0, 9))
            0: return 32'h0000_0000;
            1: return {$urandom_range(0, 7), 2'b00};
            2: return $urandom;
            default: return {$urandom, 2'b00};
        endcase
    endfunction

    // raddr_i / int_i: change in the middle of both clock phases
    initial begin
        raddr_i = A_STATUS; int_i = 6'd0;
        forever begin
            @(negedge clk); #2;
            raddr_i = rnd_raddr();
            if ($urandom_range(0, 3) == 0) int_i = $urandom;
            @(posedge clk); #2;
            raddr_i = rnd_raddr();
            if ($urandom_range(0, 7) == 0) int_i = $urandom;
        end
    end

    task automatic rnd_cycle();
        logic we, ds; logic [4:0] wa; logic [31:0] d, et, addr;
        we = ($urandom_range(0, 99) < 35);
        wa = rnd_waddr();
        d  = $urandom;
        et = rnd_except();
        ds = ($urandom_range(0, 4) < 2);
        addr = rnd_addr();
        // keep same-cycle STATUS/EPC write + exception (unspecified priority) rare
        if (we && (et == E_INT || et == E_SYS || et == E_RI || et == E_OV || et == E_TRAP || et == E_ERET)
            && (wa == A_STATUS || wa == A_EPC) && $urandom_range(0, 9) != 0)
            wa = A_CAUSE;
        if (we && wa == A_COMPARE && $urandom_range(0, 1)) d = count_m + $urandom_range(0, 12);
        if (we && wa == A_COMPARE && $urandom_range(0, 15) == 0) d = 32'd0;
        if (we && wa == A_COUNT) case ($urandom_range(0, 5))
            0: d = compare_m - $urandom_range(0, 10);
            1: d = 32'hFFFF_FFFF - $urandom_range(0, 6);
            2: d = compare_m;
            default: ;
        endcase
        if (we && wa == A_STATUS && $urandom_range(0, 1)) d[1] = 1'b0;   // EXL often 0 to let epc load
        cyc(we, wa, d, et, ds, addr);
    endtask

    initial begin
        rst = 1'b1; we_i = 1'b1; waddr_i = A_STATUS; data_i = 32'hFFFF_FFFF;
        excepttype_i = E_SYS; current_inst_addr_i = 32'h1234_5678; is_in_delayslot_i = 1'b1;
        count_m = 0; compare_m = 0;

        // ---- initial reset (writes/exceptions during reset are ignored)
        cyc(1'b1, A_COUNT, 32'h5555_5555, E_INT, 1'b1, 32'h100);
        cyc(1'b1, A_EPC, 32'h5555_5555, E_SYS, 1'b0, 32'h200);
        cyc(1'b1, A_COMPARE, 32'h3, E_ERET, 1'b0, 32'h300);
        #3 rst = 1'b0;
        nop(6);                                               // count 0,1,2,... read sweep via raddr

        // ---- COUNT writes (write replaces the increment), wrap-around
        wr(A_COUNT, 32'h0000_1000);
        nop(3);
        wr(A_COUNT, 32'hFFFF_FFFD);
        nop(5);
        wr(A_COUNT, 32'h0000_0000);
        wr(A_COUNT, 32'h0000_0000);                          // back-to-back writes
        nop(2);

        // ---- timer interrupt
        wr(A_COMPARE, count_m + 32'd6);
        until_match();
        nop(6);                                               // asserted, sticky
        wr(A_COMPARE, count_m + 32'd4);                       // de-assert
        until_match();
        wr(A_COMPARE, count_m + 32'd20);                      // write on the matching edge: stays 0
        nop(3);
        wr(A_COUNT, compare_m - 32'd3);
        until_match();
        wr(A_COUNT, 32'h0000_0100);                           // count write on the matching edge: asserts
        nop(3);
        wr(A_COUNT, compare_m);                               // count written to compare -> match next edge
        nop(3);
        wr(A_COMPARE, 32'h0000_0000);                         // compare 0: no interrupt
        wr(A_COUNT, 32'hFFFF_FFFE);
        nop(5);                                               // count passes 0 == compare
        wr(A_COMPARE, 32'hFFFF_FFFF);
        wr(A_COUNT, 32'hFFFF_FFFC);
        nop(6);                                               // match at 0xFFFFFFFF
        wr(A_COMPARE, 32'h0000_0010);
        wr(A_COMPARE, 32'h0000_0010);                         // rewrite while not matching
        nop(2);

        // ---- STATUS / EPC / CAUSE writes; non-writable addresses
        wr(A_STATUS, 32'hA5A5_5A58);                          // EXL = 0
        wr(A_EPC, 32'hDEAD_BEEF);
        wr(A_CAUSE, 32'hFFFF_FFFF);                           // IP1..0 set, other bits not writable
        nop(1);
        wr(A_CAUSE, 32'h0000_0000);
        wr(A_CAUSE, 32'h0000_0200);
        wr(A_PRID, 32'hFFFF_FFFF);
        wr(A_CONFIG, 32'h0000_0000);
        wr(5'd0, 32'h1111_1111);
        wr(5'd10, 32'h2222_2222);
        wr(5'd31, 32'h3333_3333);
        cyc(1'b0, A_STATUS, 32'h0000_0000, E_NONE, 1'b0, 32'h0);   // we_i = 0
        cyc(1'b0, A_COUNT, 32'h0000_0000, E_NONE, 1'b0, 32'h0);
        wr(A_STATUS, 32'h1000_0000);                          // back to CU0 only, EXL = 0
        nop(2);

        // ---- exceptions
        ex(E_INT,  1'b0, 32'h8000_1000);                      // epc, BD=0, EXL=1, code 0
        ex(E_SYS,  1'b1, 32'h0000_2000);                      // EXL=1: epc/BD kept, code 8
        ex(E_INT,  1'b1, 32'h0000_3000);                      // interrupt ignores EXL: epc=0x2ffc, BD=1
        ex(E_ERET, 1'b0, 32'h0);                              // EXL=0
        ex(E_RI,   1'b0, 32'h0000_4000);
        ex(E_ERET, 1'b1, 32'h0);
        ex(E_TRAP, 1'b1, 32'h0000_5000);                      // epc=0x4ffc, BD=1
        ex(E_TRAP, 1'b0, 32'h0000_5100);                      // EXL=1: kept, BD stays 1
        ex(E_ERET, 1'b0, 32'h0);
        ex(E_OV,   1'b0, 32'h0000_6000);
        ex(E_OV,   1'b1, 32'h0000_7000);                      // EXL=1: kept
        ex(E_ERET, 1'b0, 32'h0);
        ex(E_SYS,  1'b1, 32'h0000_8000);                      // epc=0x7ffc
        ex(E_ERET, 1'b0, 32'h0);
        ex(E_ERET, 1'b0, 32'h0);                              // ERET with EXL=0
        ex(E_SYS,  1'b0, 32'h0000_8800);
        ex(E_RI,   1'b1, 32'h0000_9000);                      // code 10, epc kept
        ex(E_ERET, 1'b0, 32'h0);
        ex(E_INT,  1'b1, 32'h0000_0000);                      // epc = 0xFFFFFFFC
        ex(E_ERET, 1'b0, 32'h0);
        ex(E_RI,   1'b1, 32'h0000_0002);                      // epc = 0xFFFFFFFE
        ex(E_ERET, 1'b0, 32'h0);
        ex(E_OV,   1'b1, 32'h0000_A000);                      // BD=1 (epc unchecked, see ref)
        wr(A_EPC, 32'h0BAD_F00D);
        ex(E_ERET, 1'b0, 32'h0);
        // other exception type values change nothing
        ex(32'h0000_0000, 1'b1, 32'h0000_B000);
        ex(32'h0000_0002, 1'b1, 32'h0000_B000);
        ex(32'h0000_0009, 1'b1, 32'h0000_B000);
        ex(32'h0000_000b, 1'b0, 32'h0000_B000);
        ex(32'h0000_000f, 1'b1, 32'h0000_B000);
        ex(32'h0000_0010, 1'b0, 32'h0000_B000);
        ex(32'h0000_0101, 1'b1, 32'h0000_B000);
        ex(32'h0001_0008, 1'b0, 32'h0000_B000);
        ex(32'h8000_000c, 1'b1, 32'h0000_B000);
        ex(32'h0000_001e, 1'b0, 32'h0000_B000);
        ex(32'h0000_0021, 1'b1, 32'h0000_B000);
        ex(32'hFFFF_FFFF, 1'b0, 32'h0000_B000);
        ex(E_SYS, 1'b0, 32'h0000_C000);
        ex(32'h0001_000e, 1'b0, 32'h0);                       // not ERET: EXL stays 1
        ex(32'h0000_000e, 1'b0, 32'h0);
        // EXL controlled by STATUS writes
        wr(A_STATUS, 32'h1000_0002);                          // EXL=1 by write
        ex(E_SYS, 1'b1, 32'h0000_D000);                       // epc kept
        wr(A_STATUS, 32'h1000_0001);                          // EXL=0 by write
        ex(E_SYS, 1'b1, 32'h0000_E000);                       // epc loaded
        // same-cycle combinations with disjoint effects
        cyc(1'b1, A_CAUSE, 32'hFFFF_FCFF, E_TRAP, 1'b0, 32'h0000_F000);   // cause write + exception (EXL=1)
        cyc(1'b1, A_EPC, 32'h1357_9BDF, E_SYS, 1'b1, 32'h0001_0000);      // EPC write + exception with EXL=1
        cyc(1'b1, A_COUNT, 32'h0000_0050, E_ERET, 1'b0, 32'h0);
        cyc(1'b1, A_STATUS, 32'h0000_0003, E_INT, 1'b0, 32'h0001_1000);  // STATUS write (EXL=1) + interrupt
        cyc(1'b1, A_STATUS, 32'h0000_0000, E_ERET, 1'b0, 32'h0);          // STATUS write (EXL=0) + ERET
        cyc(1'b1, A_COMPARE, count_m + 32'd2, E_RI, 1'b1, 32'h0001_2000);
        nop(4);
        // unspecified priority (write vs exception on the same bit): don't care, then resolved
        cyc(1'b1, A_STATUS, 32'h1000_0000, E_SYS, 1'b0, 32'h0001_3000);
        ex(E_ERET, 1'b0, 32'h0);
        cyc(1'b1, A_EPC, 32'h2468_ACE0, E_INT, 1'b0, 32'h0001_4000);
        wr(A_EPC, 32'h0000_0000);
        ex(E_ERET, 1'b0, 32'h0);
        nop(2);

        // ---- reset in the middle of operation (data_o = 0 while rst is high)
        wr(A_STATUS, 32'hFFFF_FFFF);
        wr(A_COMPARE, count_m + 32'd2);
        nop(4);
        #2 rst = 1'b1;
        cyc(1'b1, A_EPC, 32'h7777_7777, E_INT, 1'b1, 32'h4000);
        #4 rst = 1'b0;
        nop(3);
        ex(E_SYS, 1'b1, 32'h0000_4444);
        wr(A_CAUSE, 32'h0000_0300);
        #1 rst = 1'b1;
        cyc(1'b1, A_COUNT, 32'h7777_7777, E_SYS, 1'b0, 32'h4000);
        cyc(1'b1, A_STATUS, 32'h0, E_ERET, 1'b0, 32'h4000);
        cyc(1'b0, A_STATUS, 32'h0, E_NONE, 1'b0, 32'h4000);
        #2 rst = 1'b0;
        nop(4);

        // ---- random operation
        repeat (6000) begin
            if ($urandom_range(0, 399) == 0) begin
                #($urandom_range(1, 4)) rst = 1'b1;
                repeat ($urandom_range(1, 3)) rnd_cycle();
                #($urandom_range(1, 4)) rst = 1'b0;
            end
            rnd_cycle();
        end
        nop(4);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int err_data = 0, et_data = 0, err_count = 0, et_count = 0, err_compare = 0, et_compare = 0;
    int err_status = 0, et_status = 0, err_cause = 0, et_cause = 0, err_epc = 0, et_epc = 0;
    int err_config = 0, et_config = 0, err_prid = 0, et_prid = 0, err_timer = 0, et_timer = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ... (rising at 5, 15, 25, ...)

    logic        rst;
    logic        we_i;
    logic [4:0]  waddr_i;
    logic [4:0]  raddr_i;
    logic [31:0] data_i;
    logic [31:0] excepttype_i;
    logic [5:0]  int_i;
    logic [31:0] current_inst_addr_i;
    logic        is_in_delayslot_i;

    logic [31:0] data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref;
    logic [31:0] data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut;
    logic        timer_int_o_ref, timer_int_o_dut;

    tb_stim stim1 (
        .clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i));

    RefModule good1 (
        .clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref),
        .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref),
        .timer_int_o(timer_int_o_ref));

    TopModule top_module1 (
        .clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut),
        .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut),
        .timer_int_o(timer_int_o_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            logic bad;
            samples++;
            bad = 1'b0;
            if (data_o_ref !== (data_o_ref ^ data_o_dut ^ data_o_ref)) begin
                if (err_data == 0) et_data = $time; err_data++; bad = 1'b1;
            end
            if (count_o_ref !== (count_o_ref ^ count_o_dut ^ count_o_ref)) begin
                if (err_count == 0) et_count = $time; err_count++; bad = 1'b1;
            end
            if (compare_o_ref !== (compare_o_ref ^ compare_o_dut ^ compare_o_ref)) begin
                if (err_compare == 0) et_compare = $time; err_compare++; bad = 1'b1;
            end
            if (status_o_ref !== (status_o_ref ^ status_o_dut ^ status_o_ref)) begin
                if (err_status == 0) et_status = $time; err_status++; bad = 1'b1;
            end
            if (cause_o_ref !== (cause_o_ref ^ cause_o_dut ^ cause_o_ref)) begin
                if (err_cause == 0) et_cause = $time; err_cause++; bad = 1'b1;
            end
            if (epc_o_ref !== (epc_o_ref ^ epc_o_dut ^ epc_o_ref)) begin
                if (err_epc == 0) et_epc = $time; err_epc++; bad = 1'b1;
            end
            if (config_o_ref !== (config_o_ref ^ config_o_dut ^ config_o_ref)) begin
                if (err_config == 0) et_config = $time; err_config++; bad = 1'b1;
            end
            if (prid_o_ref !== (prid_o_ref ^ prid_o_dut ^ prid_o_ref)) begin
                if (err_prid == 0) et_prid = $time; err_prid++; bad = 1'b1;
            end
            if (timer_int_o_ref !== (timer_int_o_ref ^ timer_int_o_dut ^ timer_int_o_ref)) begin
                if (err_timer == 0) et_timer = $time; err_timer++; bad = 1'b1;
            end
            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    function automatic void hint(input string name, input int n, input int t);
        if (n) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", name, n, t);
        else   $display("Hint: Output '%s' has no mismatches.", name);
    endfunction

    final begin
        hint("data_o", err_data, et_data);
        hint("count_o", err_count, et_count);
        hint("compare_o", err_compare, et_compare);
        hint("status_o", err_status, et_status);
        hint("cause_o", err_cause, et_cause);
        hint("epc_o", err_epc, et_epc);
        hint("config_o", err_config, et_config);
        hint("prid_o", err_prid, et_prid);
        hint("timer_int_o", err_timer, et_timer);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
