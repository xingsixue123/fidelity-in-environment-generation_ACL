`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg [1:0] d0 = 0;
    reg [1:0] d1 = 0;
    reg [1:0] d2 = 0;
    reg [1:0] d3 = 0;
    reg [1:0] sel = 0;
        wire [1:0] ref_mux_out;
    wire [1:0] dut_mux_out;

        RefModule ref_i (
            .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(ref_mux_out)
        );

        TopModule dut_i (
            .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(dut_mux_out)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_mux_out === 2'hx) && ref_mux_out !== dut_mux_out) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    #1;
    repeat (400) begin #10 begin {d0,d1,d2,d3,sel} = $urandom; end end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
