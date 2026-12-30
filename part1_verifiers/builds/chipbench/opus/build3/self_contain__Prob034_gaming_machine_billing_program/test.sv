`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic [9:0] money;
    logic set;
    logic boost;
    logic [9:0] remain_ref;
    logic [9:0] remain_dut;
    logic yellow_ref;
    logic yellow_dut;
    logic red_ref;
    logic red_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_remain = 0, errortime_remain = 0;
    int errors_yellow = 0, errortime_yellow = 0;
    int errors_red = 0, errortime_red = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    function automatic int jit();
        int k;
        k = $urandom_range(0, 5);
        jit = (k < 3) ? k + 1 : k + 3;   // 1,2,3,6,7,8
    endfunction

    task automatic rst_pulse(input int cycles);
        #(jit()) rst_n = 1'b0;
        repeat (cycles) @(negedge clk);
        #(jit()) rst_n = 1'b1;
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_ref),
        .yellow(yellow_ref),
        .red(red_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_dut),
        .yellow(yellow_dut),
        .red(red_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((remain_ref ^ remain_dut ^ remain_ref) === remain_ref)) begin
                if (errors_remain == 0) errortime_remain = $time;
                errors_remain++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output remain: expected %h, got %h", $time, remain_ref, remain_dut);
            end

            if ((1'b1) && !((yellow_ref ^ yellow_dut ^ yellow_ref) === yellow_ref)) begin
                if (errors_yellow == 0) errortime_yellow = $time;
                errors_yellow++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output yellow: expected %h, got %h", $time, yellow_ref, yellow_dut);
            end

            if ((1'b1) && !((red_ref ^ red_dut ^ red_ref) === red_ref)) begin
                if (errors_red == 0) errortime_red = $time;
                errors_red++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output red: expected %h, got %h", $time, red_ref, red_dut);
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

    // a passed transaction level check counts as one sample
    task automatic aux_pass();
        samples++;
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
        rst_n = 0; money = 0; set = 0; boost = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst_n = 1;
        for (int i = 0; i < 4000; i++) begin
            @(negedge clk);
            set = ($urandom_range(0, 24) == 0);
            if ((i % 200) < 15) set = 0;           // let the balance run out regularly
            case ($urandom_range(0, 3))
                0: money = $urandom_range(0, 3);
                1: money = $urandom_range(0, 12);
                default: money = $urandom_range(0, 40);
            endcase
            if (int'(remain_ref) + int'(money) > 1000) money = 0;   // no overflow of the 10-bit balance
            if ($urandom_range(0, 9) == 0) boost = ~boost;
            if (i % 900 == 450) rst_pulse($urandom_range(1, 3));
        end
        repeat (3) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_remain) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", errors_remain, errortime_remain);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errors_yellow, errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errors_red, errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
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
