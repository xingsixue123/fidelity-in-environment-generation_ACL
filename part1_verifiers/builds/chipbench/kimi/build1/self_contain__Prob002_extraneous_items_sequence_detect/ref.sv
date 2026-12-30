module RefModule(input logic clk,rst_n,a,output logic match);
    logic [8:0] history;logic front,back;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin history<=0;front<=0;back<=0;match<=0;end else begin
            history<={history[7:0],a};front<=history[8:6]==3'b011;back<=history[2:0]==3'b110;match<=front&&back;
        end
    end
endmodule
