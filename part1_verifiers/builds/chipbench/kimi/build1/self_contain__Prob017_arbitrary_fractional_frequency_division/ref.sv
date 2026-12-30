module RefModule(input logic clk_in,rst,output logic clk_out);
    logic [4:0] count;logic [6:0] cycle_count;logic [3:0] division;
    always_ff @(posedge clk_in or negedge rst)begin
        if(!rst)begin count<=0;cycle_count<=0;division<=8;clk_out<=0;end else begin
            clk_out<=(count<=((division>>2)+1));
            if(count==division-1)begin
                count<=0;
                if(cycle_count==23)begin division<=9;cycle_count<=cycle_count+1'b1;end
                else if(cycle_count==86)begin division<=8;cycle_count<=0;end
                else cycle_count<=cycle_count+1'b1;
            end else count<=count+1'b1;
        end
    end
endmodule
