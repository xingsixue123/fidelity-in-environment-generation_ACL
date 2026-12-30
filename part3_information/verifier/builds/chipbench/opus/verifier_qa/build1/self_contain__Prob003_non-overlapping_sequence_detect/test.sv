`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_match = 0;
    int errortime_match = 0;
    int errors_not_match = 0;
    int errortime_not_match = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic data;
    logic match_ref;
    logic match_dut;
    logic not_match_ref;
    logic not_match_dut;

    task automatic bits(input logic [15:0] v, input int n);   // send v[n-1] first
        for (int i = n - 1; i >= 0; i--) @(posedge clk) data <= v[i];
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_ref),
        .not_match(not_match_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_dut),
        .not_match(not_match_dut) );

    wire tb_match = (match_ref === (match_ref ^ match_dut ^ match_ref)) && (not_match_ref === (not_match_ref ^ not_match_dut ^ not_match_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(match_ref === (match_ref ^ match_dut ^ match_ref))) begin
            if (errors_match == 0) errortime_match = $time;
            errors_match++;
        end
        if (!(not_match_ref === (not_match_ref ^ not_match_dut ^ not_match_ref))) begin
            if (errors_not_match == 0) errortime_not_match = $time;
            errors_not_match++;
        end
    end

    initial begin
        rst_n <= 1'b0; data <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        bits(16'b011100, 6);
        bits(16'b011100, 6);
        bits(16'b111100, 6);                 // first bit wrong
        bits(16'b011100, 6);
        bits(16'b011101, 6);                 // last bit wrong
        bits(16'b001110, 6);                 // shifted pattern: no match
        bits(16'b011100011100, 12);
        repeat (300) begin
            case ($urandom % 3)
                0: bits(16'b011100, 6);
                1: bits(16'b011100 ^ (16'b1 << ($urandom % 6)), 6);
                default: bits(16'($urandom), 6);
            endcase
        end
        // asynchronous reset inside a group; detection restarts with the first bit after release
        bits(16'b0111, 4);
        #3 rst_n = 1'b0;
        bits(16'b00, 2);
        #3 rst_n = 1'b1;
        bits(16'b011100, 6);
        bits(16'b0, 1);
        repeat (150) bits(($urandom % 2) ? 16'b011100 : 16'($urandom), 6);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors_match, errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (errors_not_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", errors_not_match, errortime_not_match);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
