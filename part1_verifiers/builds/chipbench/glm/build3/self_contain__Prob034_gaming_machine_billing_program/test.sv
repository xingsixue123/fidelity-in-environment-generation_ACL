`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [9:0] money,
    output logic set,
    output logic boost
);
    initial begin
        money = 10'b0;
        set = 1'b0;
        boost = 1'b0;
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            money = $urandom_range(0, 1023);
            set = $urandom_range(0, 1);
            boost = $urandom_range(0, 1);
        end
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (50) begin
            @(posedge clk);
            money = $urandom_range(0, 1023);
            set = $urandom_range(0, 1);
            boost = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;


    logic [9:0] money;
    logic set;
    logic boost;
    logic [9:0] remain;
    logic yellow;
    logic red;
    logic [9:0] remain_ref;
    logic yellow_ref;
    logic red_ref;
    logic [9:0] remain_dut;
    logic yellow_dut;
    logic red_dut;


    stimulus_gen stim1 (
        .clk,
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost)

    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_ref),
        .yellow(yellow_ref),
        .red(red_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_dut),
        .yellow(yellow_dut),
        .red(red_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(remain_ref === remain_dut && yellow_ref === yellow_dut && red_ref === red_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
