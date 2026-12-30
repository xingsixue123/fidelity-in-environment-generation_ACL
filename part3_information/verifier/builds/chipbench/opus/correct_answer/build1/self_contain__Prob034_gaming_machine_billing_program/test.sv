`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  [9:0] money;
    reg  set;
    reg  boost;
    wire [9:0] remain_ref;
    wire [9:0] remain_dut;
    wire yellow_ref;
    wire yellow_dut;
    wire red_ref;
    wire red_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_remain = 0, errt_remain = 0;
    reg en_remain = 1'b1;     // per-output compare enable
    integer err_yellow = 0, errt_yellow = 0;
    reg en_yellow = 1'b1;     // per-output compare enable
    integer err_red = 0, errt_red = 0;
    reg en_red = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_remain && (remain_ref !== (remain_ref ^ remain_dut ^ remain_ref))) begin
                    if (err_remain == 0) errt_remain = $time;
                    err_remain = err_remain + 1; bad = 1'b1;
                end
                if (en_yellow && (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref))) begin
                    if (err_yellow == 0) errt_yellow = $time;
                    err_yellow = err_yellow + 1; bad = 1'b1;
                end
                if (en_red && (red_ref !== (red_ref ^ red_dut ^ red_ref))) begin
                    if (err_red == 0) errt_red = $time;
                    err_red = err_red + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    reg [9:0] m;
    initial begin
        rst_n = 1'b0; money = 10'd0; set = 1'b0; boost = 1'b0;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst_n = 1'b1;
        for (i = 0; i < 8000; i = i + 1) begin
            @(posedge clk);
            #1;
            if ((i / 1000) % 2 == 0) begin
                // low balance: small, rare top-ups -> remain often near 0 (lights active)
                set = (({$random} % 6) == 0);
                m = {$random} % 6;
            end else begin
                set = (({$random} % 12) == 0);
                case ({$random} % 4)
                    0: m = {$random} % 4;
                    1: m = {$random} % 16;
                    2: m = {$random} % 100;
                    default: m = $random;
                endcase
            end
            if ({22'd0, remain_ref} + {22'd0, m} > 1023) m = 10'd1023 - remain_ref;   // no overflow
            money = m;
            if (({$random} % 5) == 0) boost = ~boost;
            if (({$random} % 700) == 0) begin
                #2 rst_n = 1'b0;
                if ($random & 1) begin @(posedge clk); @(posedge clk); #3 rst_n = 1'b1; end
                else begin #2 rst_n = 1'b1; end
            end
        end
        @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_remain) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", err_remain, errt_remain);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (err_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", err_yellow, errt_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (err_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", err_red, errt_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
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
