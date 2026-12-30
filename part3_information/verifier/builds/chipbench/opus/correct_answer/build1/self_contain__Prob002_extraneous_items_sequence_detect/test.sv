`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  a;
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

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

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


    integer i, j, k, n;
    reg [31:0] pat [0:7];
    integer    plen [0:7];
    task put_bit;
        input b;
        begin
            @(posedge clk);
            a <= b;
            
            #3;     // outputs of this edge are settled; asynchronous events happen here
        end
    endtask
    task put_pat;
        input integer p;
        begin
            for (j = plen[p] - 1; j >= 0; j = j - 1) put_bit(pat[p][j]);
        end
    endtask
    initial begin
        pat[0] = 9'b011000110; plen[0] = 9;
        pat[1] = 9'b011111110; plen[1] = 9;
        pat[2] = 9'b011101110; plen[2] = 9;
        pat[3] = 12'b011010110110; plen[3] = 12;
        pat[4] = 3'b011; plen[4] = 3;
        pat[5] = 3'b110; plen[5] = 3;
        rst_n = 1'b0; a = 1'b0;
        @(posedge clk); started = 1'b1;
        put_bit(1'b1); put_bit(1'b0);
        rst_n = 1'b1;
        for (i = 0; i < 3000; i = i + 1) begin
            k = {$random} % 10;
            if (k < 4) put_pat({$random} % 6);
            else put_bit($random);
            if ((match_ref === 1'b1 && ({$random} % 3) == 0) || (({$random} % 150) == 0)) begin
                // asynchronous reset between clock edges, input keeps toggling
                rst_n = 1'b0;
                put_bit($random); put_bit($random);
                rst_n = 1'b1;
            end
        end
        put_bit(1'b0); put_bit(1'b0); put_bit(1'b0);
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
