`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic pass_request
);
    initial begin
        pass_request = 1'b0;
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            pass_request = $urandom_range(0, 1);
        end
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (50) begin
            @(posedge clk);
            pass_request = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;


    logic pass_request;
    logic [7:0] clock;
    logic red;
    logic yellow;
    logic green;
    logic [7:0] clock_ref;
    logic red_ref;
    logic yellow_ref;
    logic green_ref;
    logic [7:0] clock_dut;
    logic red_dut;
    logic yellow_dut;
    logic green_dut;


    stimulus_gen stim1 (
        .clk,
        .rst_n(rst_n),
        .pass_request(pass_request)

    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_ref),
        .red(red_ref),
        .yellow(yellow_ref),
        .green(green_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_dut),
        .red(red_dut),
        .yellow(yellow_dut),
        .green(green_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(clock_ref === clock_dut && red_ref === red_dut && yellow_ref === yellow_dut && green_ref === green_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
