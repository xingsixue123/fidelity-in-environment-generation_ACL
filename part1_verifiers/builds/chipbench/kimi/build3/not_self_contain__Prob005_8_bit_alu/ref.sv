module RefModule(input [7:0] in_A, in_B, input [1:0] in_operation,
                 output logic [7:0] out_c);
    always_comb case(in_operation)
        2'b00: out_c=in_A&in_B;
        2'b01: out_c=in_A|in_B;
        2'b10: out_c=in_A+in_B;
        default: out_c=in_A+(~in_B);
    endcase
endmodule
