`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg  read_en = 0;
    reg  write_en = 0;
    reg [7:0] read_addr = 0;
    reg [7:0] write_addr = 0;
    reg [3:0] write_data = 0;
        wire [3:0] ref_read_data;
    wire [3:0] dut_read_data;

        RefModule ref_i (
            .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(ref_read_data)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(dut_read_data)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_read_data === 4'hx) && ref_read_data !== dut_read_data) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0; read_en=0; write_en=0; read_addr=0; write_addr=0; write_data=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    repeat (600) begin
        #10 begin
            read_en=$urandom; write_en=$urandom;
            read_addr=$urandom_range(0,7); write_addr=$urandom_range(0,7);
            write_data=$urandom;
        end
    end
    #2 rst_n=0;
    repeat (5) @(posedge clk);
    #2 rst_n=1;
    repeat (600) begin
        #10 begin
            read_en=$urandom; write_en=$urandom;
            read_addr=$urandom_range(0,7); write_addr=$urandom_range(0,7);
            write_data=$urandom;
        end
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
