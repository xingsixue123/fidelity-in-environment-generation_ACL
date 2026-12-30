`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_new_pc = 0; int tb_errtime_new_pc = 0; bit tb_en_new_pc = 1;
    int tb_err_flush = 0; int tb_errtime_flush = 0; bit tb_en_flush = 1;
    int tb_err_stall = 0; int tb_errtime_stall = 0; bit tb_en_stall = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    wire  [31:0] new_pc_ref;
    wire  [31:0] new_pc_dut;
    wire  flush_ref;
    wire  flush_dut;
    wire  [5:0] stall_ref;
    wire  [5:0] stall_dut;


    function automatic logic [31:0] tb_exc(input int k);
        case (k)
            0: return 32'h0; 1: return 32'h1; 2: return 32'h8; 3: return 32'ha;
            4: return 32'hd; 5: return 32'hc; 6: return 32'he; 7: return 32'h2;
            8: return 32'h8000_0000; default: return $urandom;
        endcase
    endfunction


    RefModule good1 (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref),
        .flush(flush_ref),
        .stall(stall_ref) );

    TopModule top_module1 (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut),
        .flush(flush_dut),
        .stall(stall_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_new_pc && $isunknown(new_pc_ref)) tb_refx++;
        if (tb_en_new_pc && (new_pc_ref !== (new_pc_ref ^ new_pc_dut ^ new_pc_ref))) begin
            if (tb_err_new_pc == 0) tb_errtime_new_pc = $time;
            tb_err_new_pc++;
            tb_any = 1'b1;
        end
        if (tb_en_flush && $isunknown(flush_ref)) tb_refx++;
        if (tb_en_flush && (flush_ref !== (flush_ref ^ flush_dut ^ flush_ref))) begin
            if (tb_err_flush == 0) tb_errtime_flush = $time;
            tb_err_flush++;
            tb_any = 1'b1;
        end
        if (tb_en_stall && $isunknown(stall_ref)) tb_refx++;
        if (tb_en_stall && (stall_ref !== (stall_ref ^ stall_dut ^ stall_ref))) begin
            if (tb_err_stall == 0) tb_errtime_stall = $time;
            tb_err_stall++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst = 1; excepttype_i = 0; cp0_epc_i = 0;
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = 4'b0;
        tb_chk = 1;
        // exhaustive over reset, exception class and the four stall requests
        for (int r = 0; r < 2; r++)
            for (int e = 0; e < 10; e++)
                for (int s = 0; s < 16; s++) begin
                    @(posedge clk);
                    rst <= r[0]; excepttype_i <= tb_exc(e); cp0_epc_i <= $urandom;
                    {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= s[3:0];
                end
        // random, mostly out of reset; idle cycles in between so new_pc=0 is checked often
        repeat (3000) begin
            @(posedge clk);
            rst <= ($urandom_range(0,9) == 0);
            excepttype_i <= ($urandom_range(0,1)) ? 32'h0 : tb_exc($urandom_range(0,9));
            cp0_epc_i <= $urandom;
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= ($urandom_range(0,2) == 0) ? 4'b0 : $urandom;
        end
        @(posedge clk);
        @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_new_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", tb_err_new_pc, tb_errtime_new_pc);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (tb_err_flush) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", tb_err_flush, tb_errtime_flush);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (tb_err_stall) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", tb_err_stall, tb_errtime_stall);
        else $display("Hint: Output '%s' has no mismatches.", "stall");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
