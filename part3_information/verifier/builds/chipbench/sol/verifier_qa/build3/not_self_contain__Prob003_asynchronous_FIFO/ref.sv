module RefModule #(parameter WIDTH=8, DEPTH=16)(input wire wclk, input wire rclk, input wire wrstn, input wire rrstn, input wire winc, input wire rinc, input wire [7:0] wdata, output logic wfull, output logic rempty, output logic [7:0] rdata);
localparam P=$clog2(DEPTH); logic [P:0] wbin,rbin,wgray,rgray,rs1,rs2,ws1,ws2; wire wgo=winc&&!wfull;wire rgo=rinc&&!rempty; wire [P:0] wg=(wbin>>1)^wbin;wire [P:0] rg=(rbin>>1)^rbin; assign wfull=wg=={~rs2[P:P-1],rs2[P-2:0]};assign rempty=rg==ws2;always @(posedge wclk or negedge wrstn) if(!wrstn) begin wbin<=0;wgray<=0;rs1<=0;rs2<=0;end else begin if(wgo)wbin<=wbin+1'b1;wgray<=wg;rs1<=rgray;rs2<=rs1;end always @(posedge rclk or negedge rrstn) if(!rrstn) begin rbin<=0;rgray<=0;ws1<=0;ws2<=0;end else begin if(rgo)rbin<=rbin+1'b1;rgray<=rg;ws1<=wgray;ws2<=ws1;end dual_port_RAM #(.WIDTH(WIDTH),.DEPTH(DEPTH)) mem(.wclk(wclk),.wenc(wgo&&wrstn),.waddr(wbin[P-1:0]),.wdata(wdata),.rclk(rclk),.renc(rgo&&rrstn),.raddr(rbin[P-1:0]),.rdata(rdata));
endmodule
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
