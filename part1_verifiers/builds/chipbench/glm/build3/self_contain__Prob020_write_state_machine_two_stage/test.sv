`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst
);
    initial begin
        ;
        rst = 1'b0;
        @(posedge clk);
        rst = 1'b1;
        repeat (400) begin
            @(posedge clk);
            ;
        end
        rst = 1'b0;
        @(posedge clk);
        rst = 1'b1;
        repeat (50) begin
            @(posedge clk);
            ;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;



    logic flag;
    logic flag_ref;
    logic flag_dut;


    stimulus_gen stim1 (
        .clk,
        .rst(rst)

    );

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .flag(flag_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .flag(flag_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(flag_ref === flag_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
