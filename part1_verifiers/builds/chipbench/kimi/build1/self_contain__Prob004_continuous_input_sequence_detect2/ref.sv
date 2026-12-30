module RefModule(input logic clk,rst_n,data,data_valid,output logic match);
    logic [2:0] state;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)state<=0;else if(data_valid)case(state)
            0:state<=data?0:1;1:state<=data?2:1;2:state<=data?3:1;3:state<=data?3:4;default:state<=0;
        endcase else if(state==4)state<=0;
    end
    always_comb match=rst_n&&(state==4);
endmodule
