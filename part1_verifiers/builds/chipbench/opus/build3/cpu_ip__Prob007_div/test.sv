`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst;
    logic signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic start_i;
    logic annul_i;
    logic [63:0] result_o_ref;
    logic [63:0] result_o_dut;
    logic ready_o_ref;
    logic ready_o_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_result_o = 0, errortime_result_o = 0;
    int errors_ready_o = 0, errortime_ready_o = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    task automatic pick(output logic [31:0] v);
        case ($urandom_range(0, 15))
            0: v = 32'h8000_0000;
            1: v = 32'hffff_ffff;
            2: v = 32'h7fff_ffff;
            3: v = 32'h1;
            4: v = $urandom_range(0, 20);
            5: v = -$urandom_range(1, 20);
            6: v = $urandom >> $urandom_range(0, 31);
            7: v = 32'h8000_0001;
            default: v = $urandom;
        endcase
    endtask

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_ref),
        .ready_o(ready_o_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_dut),
        .ready_o(ready_o_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((result_o_ref ^ result_o_dut ^ result_o_ref) === result_o_ref)) begin
                if (errors_result_o == 0) errortime_result_o = $time;
                errors_result_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output result_o: expected %h, got %h", $time, result_o_ref, result_o_dut);
            end

            if ((1'b1) && !((ready_o_ref ^ ready_o_dut ^ ready_o_ref) === ready_o_ref)) begin
                if (errors_ready_o == 0) errortime_ready_o = $time;
                errors_ready_o++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output ready_o: expected %h, got %h", $time, ready_o_ref, ready_o_dut);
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
        rst = 1; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0; start_i = 0; annul_i = 0;
        check_en = 1'b1;
        repeat (3) @(negedge clk);
        rst = 0;
        @(negedge clk);
        for (int op = 0; op < 330; op++) begin
            int kind, zero, h, k, k2, steps;
            // ---- choose operands
            signed_div_i = $urandom_range(0, 1);
            pick(opdata1_i);
            pick(opdata2_i);
            zero = ($urandom_range(0, 11) == 0);
            if (zero) opdata2_i = 0;
            kind = $urandom_range(0, 99);
            if (op < 40) kind = 0;                  // first operations: plain protocol
            if (op % 50 == 47) begin               // directed: annul at the last calculation edge (E33), start_i kept high
                kind = 80; zero = 0;
                if (opdata2_i == 0) opdata2_i = 32'd7;
            end
            h = $urandom_range(0, 3);               // cycles ready_o is held
            // idle gap with random operands
            repeat ($urandom_range(0, 2)) begin
                pick(opdata1_i); start_i = 0; @(negedge clk);
            end
            start_i = 1;                            // sampled at E0
            steps = zero ? 2 : 34;                  // ready_o rises at E<steps>
            if (kind < 55 || zero) begin
                // plain operation, operands stable
                repeat (steps + 1 + h) @(negedge clk);
                start_i = 0;
                @(negedge clk);
            end else if (kind < 72) begin
                // operands (and signedness) change during the calculation; signs follow E33 values
                for (int e = 1; e <= steps + 1 + h; e++) begin
                    @(negedge clk);                 // N<e>: values sampled at E<e>
                    if (e <= 33 && $urandom_range(0, 3) == 0) begin
                        pick(opdata1_i);
                        if ($urandom_range(0, 1)) pick(opdata2_i);
                        if ($urandom_range(0, 3) == 0) signed_div_i = ~signed_div_i;
                        if (opdata2_i == 0) opdata2_i = 32'h5;
                    end
                end
                start_i = 0;
                @(negedge clk);
            end else if (kind < 87) begin
                // annul at an edge in E1..E33 (calculation in progress)
                k = (op % 50 == 47) ? 33 : (op % 50 == 22) ? 1 : $urandom_range(1, 33);
                repeat (k) @(negedge clk);
                annul_i = 1;
                if ($urandom_range(0, 3) != 0 && op % 50 != 47) start_i = 0;   // usually the request is withdrawn too
                @(negedge clk);
                annul_i = 0;
                if (start_i) begin
                    // start_i still high -> a new operation starts at the next edge; let it finish
                    repeat (35 + h) @(negedge clk);
                    start_i = 0;
                    @(negedge clk);
                end else begin
                    pick(opdata1_i);
                    @(negedge clk);
                end
            end else if (kind < 95) begin
                // start_i withdrawn so that it is 0 at the edge where the result would appear
                k = $urandom_range(1, 34);
                repeat (k) @(negedge clk);
                start_i = 0;                        // 0 from E<k> on (incl. E34)
                repeat (36 - k) @(negedge clk);
            end else begin
                // synchronous reset in the middle of a calculation
                k = $urandom_range(1, 36);
                repeat (k) @(negedge clk);
                rst = 1; start_i = $urandom_range(0, 1);
                repeat ($urandom_range(1, 2)) @(negedge clk);
                rst = 0; start_i = 0;
                @(negedge clk);
            end
            // random operands while idle
            pick(opdata1_i); pick(opdata2_i); signed_div_i = $urandom;
        end
        repeat (3) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_result_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", errors_result_o, errortime_result_o);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (errors_ready_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", errors_ready_o, errortime_ready_o);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");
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
