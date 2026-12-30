module RefModule(input logic clk,rst_n,output logic [3:0] gray_out);
    logic phase;wire [3:0] binary={gray_out[3],gray_out[3]^gray_out[2],gray_out[3]^gray_out[2]^gray_out[1],gray_out[3]^gray_out[2]^gray_out[1]^gray_out[0]};
    wire [3:0] incremented=binary+1'b1;wire [3:0] next_gray=(incremented>>1)^incremented;
    always_ff @(posedge clk or negedge rst_n)begin if(!rst_n)begin gray_out<=0;phase<=0;end else begin phase<=~phase;if(phase)gray_out<=next_gray;end end
endmodule
