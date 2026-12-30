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
        reg bad, bad_alt;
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


    integer i, j, k;
    reg [3:0] last4;            // last four presented bits (newest in bit 0)
    reg [7:0] pat;
    task put_bit;
        input b;
        reg bb;
        begin
            bb = b;
            if (last4 == 4'b1011) bb = 1'b0;   // never a 1 right after a completed 1011
            @(posedge clk);
            data <= bb;
            last4 = {last4[2:0], bb};
        end
    endtask
    initial begin
        rst = 1'b0; data = 1'b0; last4 = 4'b0000;
        @(posedge clk); started = 1'b1;
        put_bit(1'b1); put_bit(1'b0);
        #3 rst = 1'b1;
        // example from the task: 10110111 -> two detections
        pat = 8'b10110111;
        for (j = 7; j >= 0; j = j - 1) put_bit(pat[j]);
        put_bit(0); put_bit(0); put_bit(0);
        for (i = 0; i < 5000; i = i + 1) begin
            k = {$random} % 10;
            if (k < 3) begin pat = 8'b1011_0110; for (j = 7; j >= 4; j = j - 1) put_bit(pat[j]); end
            else if (k < 5) begin pat = 8'b1011_0110; for (j = 7; j >= 1; j = j - 1) put_bit(pat[j]); end   // 1011011
            else put_bit($random);
            if (({$random} % 300) == 0 || (flag_ref && ({$random} % 20) == 0)) begin
                // reset (style not specified): no comparison until the next edge
                #3 rst = 1'b0; chk = 1'b0;
                put_bit($random); #1 chk = 1'b1;
                put_bit($random);
                #3 rst = 1'b1;
            end
        end
        put_bit(0); put_bit(0); put_bit(0);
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
