`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic read_en;
    logic write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    logic [3:0] read_data_ref;
    logic [3:0] read_data_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_read_data = 0, errortime_read_data = 0;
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
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((read_data_ref ^ read_data_dut ^ read_data_ref) === read_data_ref)) begin
                if (errors_read_data == 0) errortime_read_data = $time;
                errors_read_data++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output read_data: expected %h, got %h", $time, read_data_ref, read_data_dut);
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
        rst_n = 0; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst_n = 1;
        // initial contents are 0
        for (int a = 0; a < 8; a++) begin @(negedge clk); read_en = 1; read_addr = a; end
        for (int i = 0; i < 3000; i++) begin
            @(negedge clk);
            write_en = ($urandom_range(0, 2) == 0);
            read_en  = ($urandom_range(0, 3) != 0);
            write_addr = $urandom_range(0, 7);
            read_addr  = ($urandom_range(0, 5) == 0) ? write_addr : $urandom_range(0, 7);
            write_data = $urandom;
            if (i == 1500) rst_pulse($urandom_range(1, 3));
            if (i % 700 == 350) begin read_en = $urandom; rst_pulse(1); end
        end
        repeat (3) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_read_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", errors_read_data, errortime_read_data);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");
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
