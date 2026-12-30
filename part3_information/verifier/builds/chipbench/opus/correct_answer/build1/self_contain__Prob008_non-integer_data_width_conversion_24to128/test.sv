`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  valid_in;
    reg  [23:0] data_in;
    wire valid_out_ref;
    wire valid_out_dut;
    wire [127:0] data_out_ref;
    wire [127:0] data_out_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_valid_out = 0, errt_valid_out = 0;
    reg en_valid_out = 1'b1;     // per-output compare enable
    integer err_data_out = 0, errt_data_out = 0;
    reg en_data_out = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_dut), .data_out(data_out_dut));

    task check;
        reg bad, bad_alt;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_valid_out && (valid_out_ref !== (valid_out_ref ^ valid_out_dut ^ valid_out_ref))) begin
                    if (err_valid_out == 0) errt_valid_out = $time;
                    err_valid_out = err_valid_out + 1; bad = 1'b1;
                end
                if (en_data_out && (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref))) begin
                    if (err_data_out == 0) errt_data_out = $time;
                    err_data_out = err_data_out + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, dens;
    initial begin
        rst_n = 1'b0; valid_in = 1'b1; data_in = 0;
        @(posedge clk); started = 1'b1;
        @(posedge clk) data_in <= $random;
        @(posedge clk); #3 rst_n = 1'b1;
        for (i = 0; i < 5000; i = i + 1) begin
            if ((i % 300) == 0) dens = ((i / 300) % 3 == 0) ? 100 : 15 + {$random} % 80;
            @(posedge clk);
            valid_in <= ({$random} % 100) < dens;
            data_in  <= {$random, $random};
            if (({$random} % 400) == 0 || (valid_out_ref && ({$random} % 15) == 0)) begin
                // asynchronous reset between edges (long or short)
                #3 rst_n = 1'b0;
                if ($random & 1) begin @(posedge clk) data_in <= $random; @(posedge clk); #3 rst_n = 1'b1; end
                else begin #2 rst_n = 1'b1; end
            end
        end
        @(posedge clk); @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_valid_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", err_valid_out, errt_valid_out);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
        if (err_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", err_data_out, errt_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
