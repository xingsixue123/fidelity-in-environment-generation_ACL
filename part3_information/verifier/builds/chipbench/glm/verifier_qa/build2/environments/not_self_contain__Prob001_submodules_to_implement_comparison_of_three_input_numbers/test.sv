`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg [7:0] a = 0;
    reg [7:0] b = 0;
    reg [7:0] c = 0;
        wire [7:0] ref_d;
    wire [7:0] dut_d;

        RefModule ref_i (
            .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(ref_d)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(dut_d)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_d === 8'hx) && ref_d !== dut_d) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n = 0; a = 0; b = 0; c = 0;
    repeat (4) @(posedge clk);
    #2 rst_n = 1;
    repeat (300) begin
        #10 begin a = $urandom; b = $urandom; c = $urandom; end
    end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
