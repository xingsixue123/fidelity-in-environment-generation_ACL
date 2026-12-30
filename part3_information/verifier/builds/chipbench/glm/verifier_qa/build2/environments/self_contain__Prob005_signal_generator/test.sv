`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg [1:0] wave_choice = 0;
        wire [4:0] ref_wave;
    wire [4:0] dut_wave;

        RefModule ref_i (
            .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(ref_wave)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(dut_wave)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_wave === 5'hx) && ref_wave !== dut_wave) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


integer mode;
initial begin
    rst_n=0; wave_choice=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    repeat (80) @(posedge clk);
    #2 wave_choice=1;
    repeat (50) @(posedge clk);
    #2 wave_choice=2;
    repeat (80) @(posedge clk);
    #2 wave_choice=0;
    repeat (80) @(posedge clk);
    #2 rst_n=0; #20; #2 rst_n=1; wave_choice=2;
    repeat (80) @(posedge clk);
    #2 wave_choice=1;
    repeat (80) @(posedge clk);
    #2 wave_choice=0;
    repeat (80) @(posedge clk);
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
