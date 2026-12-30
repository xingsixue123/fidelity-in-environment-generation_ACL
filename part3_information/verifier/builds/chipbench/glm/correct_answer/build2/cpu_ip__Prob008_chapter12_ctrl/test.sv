`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    reg rst;
    logic [32-1:0] excepttype_i;
    logic [32-1:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    logic [32-1:0] new_pc_ref, new_pc_dut;
    logic flush_ref, flush_dut;
    logic [6-1:0] stall_ref, stall_dut;


    task drive_inputs;
        begin
            excepttype_i = $urandom;
            cp0_epc_i = $urandom;
            stallreq_from_if = $urandom & 1'b1;
            stallreq_from_id = $urandom & 1'b1;
            stallreq_from_ex = $urandom & 1'b1;
            stallreq_from_mem = $urandom & 1'b1;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({new_pc_ref, flush_ref, stall_ref}) !== ({new_pc_dut, flush_dut, stall_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask





    RefModule reference (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref),
        .flush(flush_ref),
        .stall(stall_ref)
    );

    TopModule candidate (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut),
        .flush(flush_dut),
        .stall(stall_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        excepttype_i = '0;
        cp0_epc_i = '0;
        stallreq_from_if = 1'b0;
        stallreq_from_id = 1'b0;
        stallreq_from_ex = 1'b0;
        stallreq_from_mem = 1'b0;
        rst = 1'b1;
        repeat (5000) begin

            iteration = iteration + 1;
            if (((iteration % 11) == 0)) begin
                rst = 1'b1;
            end else begin
                rst = 1'b0;
            end
            drive_inputs;
            #1;
            take_sample;
            drive_inputs;
            #1;
            take_sample;
        end
        #10;
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule

