`timescale 1 ps/1 ps

// CP0 register file (OpenMIPS style). Synchronous design: inputs change 1 time unit
// after each posedge, all outputs compared at every negedge and 1 unit before every posedge (register outputs and the
// combinational data_o read port). Reset is synchronous.
// Don't cares / avoided stimulus (behaviour not fixed by the specification):
//  - data_o for read addresses other than 9,11,12,13,14,15,16 (reference X);
//  - epc_o after an overflow exception (0xc) taken in a delay slot (reference X);
//  - we_i is never asserted to STATUS/CAUSE/EPC in the same cycle as an exception
//    type that modifies these registers (1,8,a,c,d,e) (write/exception priority);
//  - COMPARE is never written on the very edge at which count_o == compare_o != 0.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst, we_i, is_in_delayslot_i;
    logic [4:0]  waddr_i, raddr_i;
    logic [31:0] data_i, excepttype_i, current_inst_addr_i;
    logic [5:0]  int_i;

    wire [31:0] data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref;
    wire [31:0] data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut;
    wire        timer_int_o_ref, timer_int_o_dut;

    RefModule good1 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref),
        .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref),
        .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut),
        .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut),
        .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));

    wire [256:0] all_ref = {data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref, timer_int_o_ref};
    wire [256:0] all_dut = {data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut, timer_int_o_dut};

    int errors = 0, errortime = 0, samples = 0;
    int eo [9];
    int to [9];
    int n_timer = 0, n_exl_exc = 0;

    function automatic string oname(input int i);
        case (i)
            0: return "data_o";   1: return "count_o";  2: return "compare_o";
            3: return "status_o"; 4: return "cause_o";  5: return "epc_o";
            6: return "config_o"; 7: return "prid_o";   default: return "timer_int_o";
        endcase
    endfunction

    task automatic c1(input int i, input logic [31:0] r, input logic [31:0] d);
        if (r !== (r ^ d ^ r)) begin
            if (eo[i] == 0) to[i] = $time;
            eo[i]++;
        end
    endtask

    // outputs are sampled at every negedge and 1 time unit before every posedge
    event tb_sample_ev;
    always @(negedge clk) begin -> tb_sample_ev; #4 -> tb_sample_ev; end
    always @(tb_sample_ev) begin
        samples++;
        if (all_ref !== (all_ref ^ all_dut ^ all_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        c1(0, data_o_ref, data_o_dut);     c1(1, count_o_ref, count_o_dut);
        c1(2, compare_o_ref, compare_o_dut); c1(3, status_o_ref, status_o_dut);
        c1(4, cause_o_ref, cause_o_dut);   c1(5, epc_o_ref, epc_o_dut);
        c1(6, config_o_ref, config_o_dut); c1(7, prid_o_ref, prid_o_dut);
        c1(8, {31'd0, timer_int_o_ref}, {31'd0, timer_int_o_dut});
        if (timer_int_o_ref === 1'b1) n_timer++;
    end

    function automatic logic [4:0] known_addr();
        case ($urandom_range(0, 6))
            0: return 5'd9;  1: return 5'd11; 2: return 5'd12; 3: return 5'd13;
            4: return 5'd14; 5: return 5'd15; default: return 5'd16;
        endcase
    endfunction

    function automatic logic [31:0] exc_listed();
        case ($urandom_range(0, 5))
            0: return 32'h1; 1: return 32'h8; 2: return 32'ha;
            3: return 32'hc; 4: return 32'hd; default: return 32'he;
        endcase
    endfunction

    function automatic logic [31:0] exc_unlisted();
        case ($urandom_range(0, 5))
            0: return 32'h2; 1: return 32'h3; 2: return 32'hf;
            3: return 32'h10; 4: return 32'h101; default: return $urandom;
        endcase
    endfunction

    // apply one cycle of inputs (called right after a posedge); enforces the constraints
    task automatic drive(input logic r, input logic we, input logic [4:0] wa, input logic [31:0] wd,
                         input logic [31:0] exc, input logic ds, input logic [31:0] pc,
                         input logic [5:0] irq, input logic [4:0] ra);
        logic eff;
        eff = (exc == 32'h1 || exc == 32'h8 || exc == 32'ha || exc == 32'hc || exc == 32'hd || exc == 32'he);
        if (we && eff && (wa == 5'd12 || wa == 5'd13 || wa == 5'd14)) we = 1'b0;
        if (we && wa == 5'd11 && compare_o_ref != 32'd0 && count_o_ref == compare_o_ref) we = 1'b0;
        rst = r; we_i = we; waddr_i = wa; data_i = wd; excepttype_i = exc;
        is_in_delayslot_i = ds; current_inst_addr_i = pc; int_i = irq; raddr_i = ra;
        @(posedge clk); #1;
    endtask

    task automatic idle_cycle(input logic [4:0] ra);
        drive(0, 0, $urandom, $urandom, 32'h0, $urandom, $urandom, int_i, ra);
    endtask

    task automatic write_reg(input logic [4:0] wa, input logic [31:0] wd, input logic [4:0] ra);
        drive(0, 1, wa, wd, 32'h0, $urandom, $urandom, int_i, ra);
    endtask

    task automatic exc_cycle(input logic [31:0] exc, input logic ds, input logic [31:0] pc, input logic [4:0] ra);
        drive(0, 0, $urandom, $urandom, exc, ds, pc, int_i, ra);
    endtask

    initial begin
        rst = 1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0; excepttype_i = 0;
        int_i = 0; current_inst_addr_i = 0; is_in_delayslot_i = 0;
        repeat (3) @(posedge clk);
        #1;
        // reads of every register right after reset (including during reset)
        for (int a = 9; a <= 16; a++) drive(1, 1, a, 32'hFFFF_FFFF, 32'h1, 1, 32'h100, 6'h3F, a);   // data_o = 0 during reset
        for (int a = 0; a < 32; a++) drive(0, 0, 0, 0, 0, 0, 0, 0, a);
        // writes to every address (only 9,11,12,13,14 are writable), read back
        for (int a = 0; a < 32; a++) begin
            write_reg(a, 32'hFFFF_FFFF, a);
            idle_cycle(a);
            write_reg(a, 32'hA5A5_5A5A, a);
            idle_cycle(a);
            idle_cycle(5'd13);
        end
        write_reg(5'd13, 32'h0000_0000, 5'd13);
        write_reg(5'd12, 32'h1000_0000, 5'd12);              // EXL = 0
        // interrupt lines
        for (int i = 0; i < 64; i += 7) drive(0, 0, 0, 0, 0, 0, 0, i, 5'd13);
        // timer: compare = count + 5, wait, then clear by writing compare
        write_reg(5'd11, count_o_ref + 32'd6, 5'd11);
        repeat (10) idle_cycle(5'd9);
        write_reg(5'd11, 32'd0, 5'd11);                      // clears, compare = 0 never fires
        repeat (5) idle_cycle(5'd11);
        write_reg(5'd9, 32'hFFFF_FFF0, 5'd9);                // wrap-around of count
        repeat (20) idle_cycle(5'd9);
        write_reg(5'd11, 32'd3, 5'd11);
        write_reg(5'd9, 32'd1, 5'd9);                        // count reaches compare later
        repeat (5) idle_cycle(5'd9);
        write_reg(5'd9, 32'd100, 5'd9);                      // count write does not clear timer
        repeat (3) idle_cycle(5'd9);
        write_reg(5'd11, 32'd200, 5'd11);
        // every listed exception, with EXL = 0 and EXL = 1, in and out of delay slot
        for (int k = 0; k < 6; k++)
            for (int ds = 0; ds < 2; ds++) begin
                logic [31:0] e;
                e = (k == 0) ? 32'h1 : (k == 1) ? 32'h8 : (k == 2) ? 32'ha : (k == 3) ? 32'hd : (k == 4) ? 32'hc : 32'he;
                write_reg(5'd12, 32'h1000_0000, 5'd12);      // EXL = 0
                exc_cycle(e, ds, $urandom, 5'd14);
                idle_cycle(5'd13);
                exc_cycle(32'h8, !ds, $urandom, 5'd14);      // second exception while EXL = 1
                idle_cycle(5'd14);
                exc_cycle(32'h1, !ds, $urandom, 5'd13);      // interrupt while EXL = 1
                idle_cycle(5'd12);
                exc_cycle(32'he, ds, $urandom, 5'd12);       // ERET
                idle_cycle(5'd12);
                exc_cycle(exc_unlisted(), ds, $urandom, 5'd12);
                idle_cycle(5'd13);
            end
        // write to COUNT / COMPARE in the same cycle as an exception
        drive(0, 1, 5'd9, 32'h55, 32'h8, 0, 32'h1000, 6'h3F, 5'd9);
        drive(0, 1, 5'd11, 32'h77, 32'he, 0, 32'h1000, 6'h00, 5'd11);
        drive(0, 1, 5'd12, 32'h1000_00FF, 32'h3, 0, 32'h1000, 6'h00, 5'd12);
        drive(0, 1, 5'd14, 32'h1234, 32'h7, 0, 32'h1000, 6'h00, 5'd14);
        idle_cycle(5'd14);
        // reset in the middle of operation
        drive(1, 0, 0, 0, 32'h1, 1, 32'h444, 6'h15, 5'd14);
        drive(1, 1, 5'd12, 32'hFFFF_FFFF, 32'h0, 0, 0, 6'h15, 5'd12);
        idle_cycle(5'd12);
        // constrained random
        for (int n = 0; n < 20000; n++) begin
            logic        r, we, ds;
            logic [4:0]  wa, ra;
            logic [31:0] wd, exc, pc;
            logic [5:0]  irq;
            int          x;
            r  = ($urandom_range(0, 799) == 0);
            x  = $urandom_range(0, 99);
            exc = (x < 70) ? 32'h0 : (x < 95) ? exc_listed() : exc_unlisted();
            ds = $urandom; pc = $urandom;
            irq = ($urandom_range(0, 9) == 0) ? 6'($urandom) : int_i;
            we = ($urandom_range(0, 99) < 30);
            wa = ($urandom_range(0, 99) < 80) ? known_addr() : 5'($urandom);
            wd = $urandom;
            x  = $urandom_range(0, 99);
            if (wa == 5'd11 && x < 60) wd = count_o_ref + $urandom_range(1, 20);
            if (wa == 5'd9  && x < 40) wd = compare_o_ref - $urandom_range(0, 10);
            if (wa == 5'd12 && x < 70) wd[1] = 1'b0;          // keep EXL toggling
            ra = ($urandom_range(0, 99) < 85) ? known_addr() : 5'($urandom);
            if (r) begin
                drive(1, we, wa, wd, exc, ds, pc, irq, ra);
                if ($urandom_range(0, 1)) drive(1, 0, 0, 0, 0, 0, 0, irq, ra);
            end
            else drive(0, we, wa, wd, exc, ds, pc, irq, ra);
        end
        idle_cycle(5'd9);
        @(negedge clk);
        #1 $finish;
    end

    integer fi;
    final begin
        for (fi = 0; fi < 9; fi = fi + 1) begin
            if (eo[fi]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", oname(fi), eo[fi], to[fi]);
            else $display("Hint: Output '%s' has no mismatches.", oname(fi));
        end
        $display("Hint: %0d samples with timer_int_o=1 in the reference", n_timer);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
