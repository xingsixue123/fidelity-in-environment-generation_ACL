`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg [7:0] A = 0;
    reg [7:0] B = 0;
    reg  vld_in = 0;
        wire [15:0] ref_lcm_out;
    wire [15:0] dut_lcm_out;
    wire [7:0] ref_mcd_out;
    wire [7:0] dut_mcd_out;
    wire  ref_vld_out;
    wire  dut_vld_out;

        RefModule ref_i (
            .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(ref_lcm_out),
        .mcd_out(ref_mcd_out),
        .vld_out(ref_vld_out)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(dut_lcm_out),
        .mcd_out(dut_mcd_out),
        .vld_out(dut_vld_out)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_lcm_out === 16'hx) && ref_lcm_out !== dut_lcm_out) stats_errors = stats_errors + 1;
        if (!(ref_mcd_out === 8'hx) && ref_mcd_out !== dut_mcd_out) stats_errors = stats_errors + 1;
        if (!(ref_vld_out === 1'bx) && ref_vld_out !== dut_vld_out) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0; A=0; B=0; vld_in=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    #10 begin A=6; B=4; vld_in=1; end
    #10 vld_in=0;
    repeat (15) @(posedge clk);
    #10 begin A=12; B=18; vld_in=1; end
    #10 vld_in=0;
    repeat (30) @(posedge clk);
    #10 begin A=255; B=1; vld_in=1; end
    #10 vld_in=0;
    repeat (50) @(posedge clk);
    #10 begin A=255; B=1; vld_in=1; end
    #10 vld_in=0;
    #10 begin A=0; B=7; vld_in=1; end
    #10 vld_in=0;
    repeat (250) @(posedge clk);
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
