`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    wire data_ref;
    wire data_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_data = 0, errt_data = 0;
    reg en_data = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_data && (data_ref !== (data_ref ^ data_dut ^ data_ref))) begin
                    if (err_data == 0) errt_data = $time;
                    err_data = err_data + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        rst_n = 1'b0;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst_n = 1'b1;
        for (i = 0; i < 1500; i = i + 1) begin
            @(posedge clk);
            if (({$random} % 60) == 0 || (data_ref && ({$random} % 40) == 0)) begin
                #3 rst_n = 1'b0;
                if ($random & 1) begin @(posedge clk); @(posedge clk); #3 rst_n = 1'b1; end
                else begin #2 rst_n = 1'b1; end
            end
        end
        #1 $finish;
    end


    final begin
        if (err_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data", err_data, errt_data);
        else $display("Hint: Output '%s' has no mismatches.", "data");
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
