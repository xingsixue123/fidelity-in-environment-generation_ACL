`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic [1:0] wave_choice;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [4:0] ref_wave;
    wire [4:0] cand_wave;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(ref_wave)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(cand_wave)
    );

    initial rst_n = 1'b0;
    initial wave_choice = '0;

    task automatic randomize_inputs(input integer step);
        begin
            wave_choice = $urandom % (2 ** (1 + 1));
        wave_choice = ((cycle / 60) % 3);
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_wave !== cand_wave) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) rst_n = 1'b0;
            if (cycle % 97 == 0 && cycle != 0) rst_n = 1'b1;
            #(10 - 2);
        end
        #20;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
