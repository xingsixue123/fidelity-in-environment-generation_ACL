module RefModule(input logic clk,rst,data,output logic flag);
    logic [2:0] state;
    always_ff @(posedge clk or negedge rst)begin
        if(!rst)begin state<=0;flag<=0;end
        else begin
            flag<=(state==4);
            case(state)
                0:state<=data?1:0;
                1:state<=data?1:2;
                2:state<=data?3:0;
                3:state<=data?4:2;
                default:state<=data?1:2;
            endcase
        end
    end
endmodule
