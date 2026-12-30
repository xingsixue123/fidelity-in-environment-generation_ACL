`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  valid_a;
    reg  data_a;
    wire ready_a_ref;
    wire ready_a_dut;
    wire valid_b_ref;
    wire valid_b_dut;
    wire [5:0] data_b_ref;
    wire [5:0] data_b_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_ready_a = 0, errt_ready_a = 0;
    reg en_ready_a = 1'b1;     // per-output compare enable
    integer err_valid_b = 0, errt_valid_b = 0;
    reg en_valid_b = 1'b1;     // per-output compare enable
    integer err_data_b = 0, errt_data_b = 0;
    reg en_data_b = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));

    task check;
        reg bad, bad_alt;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_ready_a && (ready_a_ref !== (ready_a_ref ^ ready_a_dut ^ ready_a_ref))) begin
                    if (err_ready_a == 0) errt_ready_a = $time;
                    err_ready_a = err_ready_a + 1; bad = 1'b1;
                end
                if (en_valid_b && (valid_b_ref !== (valid_b_ref ^ valid_b_dut ^ valid_b_ref))) begin
                    if (err_valid_b == 0) errt_valid_b = $time;
                    err_valid_b = err_valid_b + 1; bad = 1'b1;
                end
                if (en_data_b && (data_b_ref !== (data_b_ref ^ data_b_dut ^ data_b_ref))) begin
                    if (err_data_b == 0) errt_data_b = $time;
                    err_data_b = err_data_b + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, dens;
    initial begin
        rst_n = 1'b0; valid_a = 1'b1; data_a = 1'b1;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst_n = 1'b1;          // bits presented before ready_a rises are not received
        for (i = 0; i < 6000; i = i + 1) begin
            if ((i % 500) == 0) dens = 20 + {$random} % 81;
            @(posedge clk);
            valid_a <= ({$random} % 100) < dens;
            data_a  <= $random;
            if (({$random} % 250) == 0) begin
                #3 rst_n = 1'b0;                     // asynchronous reset, partial word discarded
                if ($random & 1) begin @(posedge clk) valid_a <= 1'b1; @(posedge clk); #3 rst_n = 1'b1; end
                else begin #2 rst_n = 1'b1; end
            end else if (valid_b_ref && ({$random} % 8) == 0) begin
                #3 rst_n = 1'b0; #2 rst_n = 1'b1;    // short reset while valid_b is high
            end
        end
        @(posedge clk); @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", err_ready_a, errt_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (err_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", err_valid_b, errt_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (err_data_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", err_data_b, errt_data_b);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
