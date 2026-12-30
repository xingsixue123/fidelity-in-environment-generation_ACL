module RefModule(input logic clk,rst_n,input logic [9:0] money,input logic set,boost,output logic [9:0] remain,output logic yellow,red);
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin remain<=0;yellow<=0;red<=0;end
        else begin
            yellow<=(remain>0&&remain<10);red<=boost?(remain<2):(remain<1);
            if(set)remain<=remain+money;
            else if(boost)begin if(remain>=2)remain<=remain-2;end
            else if(remain>=1)remain<=remain-1'b1;
        end
    end
endmodule
