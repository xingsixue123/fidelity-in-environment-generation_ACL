`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;
    logic [7:0] out_c_ref;
    logic [7:0] out_c_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_out_c = 0, errortime_out_c = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    function automatic [7:0] corner(input int i);
        case (i) 0: corner = 8'h00; 1: corner = 8'h01; 2: corner = 8'hff; 3: corner = 8'h80;
                 4: corner = 8'h7f; default: corner = 8'h55; endcase
    endfunction

    RefModule good1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_ref) );

    TopModule top_module1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((out_c_ref ^ out_c_dut ^ out_c_ref) === out_c_ref)) begin
                if (errors_out_c == 0) errortime_out_c = $time;
                errors_out_c++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output out_c: expected %h, got %h", $time, out_c_ref, out_c_dut);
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
        in_A = 0; in_B = 0; in_operation = 0;
        @(negedge clk); check_en = 1'b1;
        for (int op = 0; op < 4; op++)
            for (int i = 0; i < 6; i++)
                for (int j = 0; j < 6; j++) begin
                    in_operation = op[1:0]; in_A = corner(i); in_B = corner(j);
                    @(negedge clk);
                end
        repeat (3000) begin
            in_A = $urandom; in_B = $urandom; in_operation = $urandom;
            @(negedge clk);
        end
        $finish;
    end

    final begin
        if (errors_out_c) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", errors_out_c, errortime_out_c);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");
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
