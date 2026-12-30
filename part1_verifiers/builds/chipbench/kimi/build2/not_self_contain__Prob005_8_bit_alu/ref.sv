module RefModule(input logic [7:0] in_A,in_B,input logic [1:0] in_operation,output logic [7:0] out_c);
    always_comb case(in_operation)0:out_c=in_A&in_B;1:out_c=in_A|in_B;2:out_c=in_A+in_B;default:out_c=in_A+(~in_B);endcase
endmodule
