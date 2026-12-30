`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst;
    reg  data;
    wire flag_ref;
    wire flag_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_flag = 0, errt_flag = 0;
    reg en_flag = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_flag && (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref))) begin
                    if (err_flag == 0) errt_flag = $time;
                    err_flag = err_flag + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        rst = 1'b0; data = 1'b1;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst = 1'b1;
        for (i = 0; i < 4000; i = i + 1) begin
            @(posedge clk);
            data <= (({$random} % 10) < 6);
            if (({$random} % 200) == 0 || (flag_ref && ({$random} % 10) == 0)) begin
                #3 rst = 1'b0;
                if ($random & 1) begin @(posedge clk) data <= 1'b1; @(posedge clk); #3 rst = 1'b1; end
                else begin #2 rst = 1'b1; end
            end
        end
        @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", err_flag, errt_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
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
