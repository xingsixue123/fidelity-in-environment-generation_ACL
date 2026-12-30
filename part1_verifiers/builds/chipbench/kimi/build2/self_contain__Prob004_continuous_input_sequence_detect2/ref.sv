module RefModule(input logic clk,rst_n,data,data_valid,output logic match);
    logic [2:0] state;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)state<=0;
        else case(state)
            0:if(data_valid)state<=data?0:1;
            1:if(data_valid)state<=data?2:1;
            2:if(data_valid)state<=data?3:0;
            3:if(data_valid)state<=data?0:4;
            default:state<=0;
        endcase
    end
    assign match=rst_n&&(state==4);
endmodule
