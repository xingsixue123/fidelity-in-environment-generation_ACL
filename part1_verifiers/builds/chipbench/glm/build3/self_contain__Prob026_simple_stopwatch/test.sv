`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst_n
);
    initial begin
        ;
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            ;
        end
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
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

    logic rst_n;



    logic [5:0] second;
    logic [5:0] minute;
    logic [5:0] second_ref;
    logic [5:0] minute_ref;
    logic [5:0] second_dut;
    logic [5:0] minute_dut;


    stimulus_gen stim1 (
        .clk,
        .rst_n(rst_n)

    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_ref),
        .minute(minute_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_dut),
        .minute(minute_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(second_ref === second_dut && minute_ref === minute_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
