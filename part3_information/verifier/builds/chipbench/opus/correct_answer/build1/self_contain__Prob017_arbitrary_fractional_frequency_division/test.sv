`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst;
    wire clk_out_ref;
    wire clk_out_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_clk_out = 0, errt_clk_out = 0;
    reg en_clk_out = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    reg clk_in = 1'b0;
    initial forever #5 clk_in = ~clk_in;
    reg started = 1'b0;
    always @(posedge clk_in) begin #2; if (started) check(); end
    always @(negedge clk_in) begin #2; if (started) check(); end

    RefModule good1 (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_ref));
    TopModule top_module1 (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_clk_out && (clk_out_ref !== (clk_out_ref ^ clk_out_dut ^ clk_out_ref))) begin
                    if (err_clk_out == 0) errt_clk_out = $time;
                    err_clk_out = err_clk_out + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, n;
    initial begin
        rst = 1'b0;
        @(posedge clk_in); started = 1'b1;
        @(posedge clk_in); #3 rst = 1'b1;
        repeat (400) @(posedge clk_in);
        for (i = 0; i < 12; i = i + 1) begin
            n = 30 + {$random} % 200;
            repeat (n) @(posedge clk_in);
            // clk_out must be 0 as soon as rst is low
            #3 rst = 1'b0;
            repeat (1 + {$random} % 3) @(posedge clk_in);
            #(3 + 5 * ($random & 1)) rst = 1'b1;
        end
        repeat (300) @(posedge clk_in);
        #1 $finish;
    end


    final begin
        if (err_clk_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out", err_clk_out, errt_clk_out);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out");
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
