`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  data;
    wire match_ref;
    wire match_dut;
    wire not_match_ref;
    wire not_match_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_match = 0, errt_match = 0;
    reg en_match = 1'b1;     // per-output compare enable
    integer err_not_match = 0, errt_not_match = 0;
    reg en_not_match = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_match && (match_ref !== (match_ref ^ match_dut ^ match_ref))) begin
                    if (err_match == 0) errt_match = $time;
                    err_match = err_match + 1; bad = 1'b1;
                end
                if (en_not_match && (not_match_ref !== (not_match_ref ^ not_match_dut ^ not_match_ref))) begin
                    if (err_not_match == 0) errt_not_match = $time;
                    err_not_match = err_not_match + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, j, g;
    reg [5:0] grp;
    task put_bit;
        input b;
        begin @(posedge clk); data <= b; end
    endtask
    task put_grp;
        input [5:0] v;
        begin for (j = 5; j >= 0; j = j - 1) put_bit(v[j]); end
    endtask
    initial begin
        rst_n = 1'b0; data = 1'b0;
        @(posedge clk); started = 1'b1;
        put_bit(1'b0); put_bit(1'b1);
        #3 rst_n = 1'b1;
        for (i = 0; i < 700; i = i + 1) begin
            case ({$random} % 8)
                0, 1, 2: grp = 6'b011100;
                3, 4:    grp = 6'b011100 ^ (6'b1 << ({$random} % 6));   // one wrong bit
                5:       grp = 6'b111100;                               // first bit wrong
                default: grp = $random;
            endcase
            put_grp(grp);
            if (({$random} % 25) == 0) begin
                // asynchronous reset in the middle of a group: grouping restarts after release
                g = {$random} % 6;
                for (j = 0; j < g; j = j + 1) put_bit($random);
                if ($random & 1) begin
                    #3 rst_n = 1'b0;
                    put_bit($random); put_bit($random);
                    #3 rst_n = 1'b1;
                end else begin
                    // short pulse between two clock edges (asynchronous reset must act)
                    @(posedge clk); data <= $random;
                    #3 rst_n = 1'b0;
                    #3 rst_n = 1'b1;
                end
            end
        end
        put_grp(6'b011100); put_grp(6'b000000);
        #1 $finish;
    end


    final begin
        if (err_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", err_match, errt_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (err_not_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", err_not_match, errt_not_match);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");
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
