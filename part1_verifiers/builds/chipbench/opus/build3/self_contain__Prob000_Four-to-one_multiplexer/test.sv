`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic [1:0] d0;
    logic [1:0] d1;
    logic [1:0] d2;
    logic [1:0] d3;
    logic [1:0] sel;
    logic [1:0] mux_out_ref;
    logic [1:0] mux_out_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_mux_out = 0, errortime_mux_out = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    RefModule good1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_ref) );

    TopModule top_module1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((mux_out_ref ^ mux_out_dut ^ mux_out_ref) === mux_out_ref)) begin
                if (errors_mux_out == 0) errortime_mux_out = $time;
                errors_mux_out++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output mux_out: expected %h, got %h", $time, mux_out_ref, mux_out_dut);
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
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 2'b00;
        @(negedge clk); check_en = 1'b1;
        // the given input values, sel 00 -> 01 -> 10 -> 11
        repeat (2) for (int s = 0; s < 4; s++) begin sel = s[1:0]; @(negedge clk); end
        // all data/select combinations
        for (int i = 0; i < 1024; i++) begin {d0, d1, d2, d3, sel} = i[9:0]; @(negedge clk); end
        repeat (500) begin {d0, d1, d2, d3, sel} = $urandom; @(negedge clk); end
        $finish;
    end

    final begin
        if (errors_mux_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", errors_mux_out, errortime_mux_out);
        else $display("Hint: Output '%s' has no mismatches.", "mux_out");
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
