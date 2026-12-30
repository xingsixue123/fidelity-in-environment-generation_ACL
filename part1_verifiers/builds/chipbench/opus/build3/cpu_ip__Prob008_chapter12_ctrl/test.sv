`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    logic [31:0] new_pc_ref;
    logic [31:0] new_pc_dut;
    logic flush_ref;
    logic flush_dut;
    logic [5:0] stall_ref;
    logic [5:0] stall_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_new_pc = 0, errortime_new_pc = 0;
    int errors_flush = 0, errortime_flush = 0;
    int errors_stall = 0, errortime_stall = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    logic [31:0] codes [0:7];
    initial begin
        codes[0] = 32'h0; codes[1] = 32'h1; codes[2] = 32'h8; codes[3] = 32'ha;
        codes[4] = 32'hd; codes[5] = 32'hc; codes[6] = 32'he; codes[7] = 32'h0000_0100;
    end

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

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((new_pc_ref ^ new_pc_dut ^ new_pc_ref) === new_pc_ref)) begin
                if (errors_new_pc == 0) errortime_new_pc = $time;
                errors_new_pc++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output new_pc: expected %h, got %h", $time, new_pc_ref, new_pc_dut);
            end

            if ((1'b1) && !((flush_ref ^ flush_dut ^ flush_ref) === flush_ref)) begin
                if (errors_flush == 0) errortime_flush = $time;
                errors_flush++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output flush: expected %h, got %h", $time, flush_ref, flush_dut);
            end

            if ((1'b1) && !((stall_ref ^ stall_dut ^ stall_ref) === stall_ref)) begin
                if (errors_stall == 0) errortime_stall = $time;
                errors_stall++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output stall: expected %h, got %h", $time, stall_ref, stall_dut);
            end

            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
                shown++;
            end
        end
    endtask

    // protocol / transaction level failures detected by the stimulus process
    task automatic aux_fail(input string msg);
        if (aux_errors == 0) aux_errortime = $time;
        aux_errors++;
        errors++;
        samples++;
        if (shown < 12) $display("Mismatch at time %0t: %s", $time, msg);
        shown++;
    endtask

    initial begin
        #4;
        forever begin
            do_check();
            #5;
        end
    end

    // ---- stimulus ----
    initial begin
        rst = 1; excepttype_i = 0; cp0_epc_i = 0;
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = 4'b0;
        @(negedge clk); check_en = 1'b1;
        // exhaustive over the listed exception codes x stall requests x rst
        for (int r = 0; r < 2; r++)
            for (int e = 0; e < 8; e++)
                for (int s = 0; s < 16; s++) begin
                    rst = (r == 0);
                    excepttype_i = codes[e];
                    cp0_epc_i = $urandom;
                    {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = s[3:0];
                    @(negedge clk);
                end
        repeat (3000) begin
            rst = ($urandom_range(0, 9) == 0);
            case ($urandom_range(0, 9))
                0, 1, 2, 3: excepttype_i = 32'h0;
                4: excepttype_i = $urandom;          // unlisted code: flush=1, stall=0, new_pc don't care
                default: excepttype_i = codes[$urandom_range(1, 6)];
            endcase
            cp0_epc_i = $urandom;
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = $urandom;
            if ($urandom_range(0, 2) == 0)
                {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = 4'b0;
            @(negedge clk);
        end
        $finish;
    end

    final begin
        if (errors_new_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", errors_new_pc, errortime_new_pc);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (errors_flush) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", errors_flush, errortime_flush);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (errors_stall) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", errors_stall, errortime_stall);
        else $display("Hint: Output '%s' has no mismatches.", "stall");
        if (aux_errors) $display("Hint: %0d protocol/transaction check failures. First at time %0d.", aux_errors, aux_errortime);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
