`timescale 1ps/1ps
module Ref_memory(input logic read_enable, input logic [15:0] read_address, inout wire [15:0] data);
    logic [15:0] mem [0:255];
    initial begin
        mem[0]=16'h4100; mem[1]=16'h4207; mem[2]=16'hF6C0; mem[3]=16'hF01C;
        mem[4]=16'hF900; mem[5]=16'h5503; mem[6]=16'h66AB; mem[7]=16'hF01C;
        mem[8]=16'h1401; mem[9]=16'h9000;
    end
    assign data = read_enable ? mem[read_address] : 16'bz;
endmodule

module tb;
    logic clk=0,reset_n=0,inputReady=1;
    logic ref_readM,dut_readM;
    logic [15:0] ref_address,dut_address,ref_num_inst,dut_num_inst;
    logic [15:0] ref_output_port,dut_output_port;
    wire [15:0] shared_data;
    logic shared_read_enable;
    logic [15:0] shared_address;
    int errors,samples; bit finish_flag=0,strobe=0;

    initial forever #5 clk=~clk;
    assign shared_read_enable=ref_readM || dut_readM;
    assign shared_address=ref_readM ? ref_address : dut_address;
    Ref_memory memory_i(.read_enable(shared_read_enable),.read_address(shared_address),.data(shared_data));

    task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
    task compare;
        if (ref_readM !== dut_readM || ref_address !== dut_address || ref_num_inst !== dut_num_inst) begin
            if (!errors) $display("First mismatch readM=%b/%b addr=%h/%h num=%h/%h",ref_readM,dut_readM,ref_address,dut_address,ref_num_inst,dut_num_inst);
            errors++;
        end
        if (ref_output_port !== dut_output_port) begin
            if (!errors) $display("First output_port mismatch %h/%h",ref_output_port,dut_output_port);
            errors++;
        end
        samples++;
    endtask
    initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
    initial begin
        repeat(5) @(posedge clk); reset_n=1;
        repeat(500) @(posedge clk); reset_n=0;
        repeat(5) @(posedge clk); reset_n=1;
        repeat(1000) @(posedge clk);
        #3 finish_flag=1;
    end
    RefModule ref_i(.readM(ref_readM),.address(ref_address),.data(shared_data),.inputReady,.reset_n,.clk,.num_inst(ref_num_inst),.output_port(ref_output_port));
    TopModule dut_i(.readM(dut_readM),.address(dut_address),.data(shared_data),.inputReady,.reset_n,.clk,.num_inst(dut_num_inst),.output_port(dut_output_port));
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
