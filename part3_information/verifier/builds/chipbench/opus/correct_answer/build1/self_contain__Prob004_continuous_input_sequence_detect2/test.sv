`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  data;
    reg  data_valid;
    wire match_ref;
    wire match_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_match = 0, errt_match = 0;
    reg en_match = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_match && (match_ref !== (match_ref ^ match_dut ^ match_ref))) begin
                    if (err_match == 0) errt_match = $time;
                    err_match = err_match + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, j, k;
    reg [3:0] pat;
    task put_bit;
        input b;
        input v;
        begin @(posedge clk); data <= b; data_valid <= v; end
    endtask
    initial begin
        rst_n = 1'b0; data = 1'b0; data_valid = 1'b0;
        @(posedge clk); started = 1'b1;
        put_bit(1'b0, 1'b1); put_bit(1'b1, 1'b1);
        #3 rst_n = 1'b1;
        for (i = 0; i < 1500; i = i + 1) begin
            k = {$random} % 10;
            if (k < 5) begin
                // the sequence 0110, possibly with invalid cycles in between
                pat = 4'b0110;
                for (j = 3; j >= 0; j = j - 1) begin
                    while (({$random} % 4) == 0) put_bit($random, 1'b0);
                    put_bit(pat[j], 1'b1);
                end
                // the accept cycle: valid 0 / valid 1 / invalid
                case ({$random} % 3)
                    0: put_bit(1'b0, 1'b1);
                    1: put_bit(1'b1, 1'b1);
                    default: put_bit($random, 1'b0);
                endcase
            end else begin
                put_bit($random, ({$random} % 4) != 0);
            end
            if (({$random} % 200) == 0) begin
                #3 rst_n = 1'b0;
                put_bit(1'b0, 1'b1); put_bit(1'b1, 1'b1);
                #3 rst_n = 1'b1;
            end
        end
        put_bit(1'b0, 1'b0); put_bit(1'b0, 1'b0);
        #1 $finish;
    end


    final begin
        if (err_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", err_match, errt_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
